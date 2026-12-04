use aws_lc_rs::digest::{Context, SHA384, digest};
use rustls::client::danger::HandshakeSignatureValid;
use rustls::crypto::{CryptoProvider, verify_tls13_signature};
use rustls::pki_types::{CertificateDer, UnixTime};
use rustls::server::{
    WebPkiClientVerifier,
    danger::{ClientCertVerified, ClientCertVerifier},
};
use rustls::{
    CertificateError, CommonState, DigitallySignedStruct, DistinguishedName, Error, RootCertStore,
    SignatureScheme,
};
use serde::Deserialize;
use std::collections::HashMap;
use std::fs::File;
use std::io::{self, Read, Write};
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use super::credentials::LeafPins;
use super::state::{EnrollmentRevision, ReceiverState, fingerprint_hex, hash_field};
use super::tls::{
    load_roots, presented_workload_uri, session_identity, valid_did, valid_workload_uri,
};
use super::{MAX_IPC_BYTES, PROFILE};

const MAX_LEASE_SECONDS: u64 = 300;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct EnrollmentFile {
    revision: u64,
    valid_until_unix: u64,
    peers: Vec<PeerEnrollment>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PeerEnrollment {
    agent_did: String,
    workload_uri: String,
    trust_bundle: PathBuf,
    #[serde(default)]
    leaf_sha384: LeafPins,
}

#[derive(Clone, Debug)]
struct EnrolledPeer {
    agent_did: String,
    generation: u64,
    roots: Arc<RootCertStore>,
    leaf_sha384: LeafPins,
    verifier: Arc<dyn ClientCertVerifier>,
}

#[derive(Debug)]
struct Snapshot {
    revision: EnrollmentRevision,
    valid_until_unix: u64,
    deadline: Instant,
    encoded: Vec<u8>,
    peers: HashMap<String, EnrolledPeer>,
}

#[derive(Debug)]
pub(super) struct Enrollments {
    file: PathBuf,
    provider: Arc<CryptoProvider>,
    state: Arc<ReceiverState>,
    require_leaf_pins: bool,
    active: Mutex<Option<Snapshot>>,
}

pub(super) struct AuthenticatedPeer {
    pub agent_did: String,
    pub workload_uri: String,
    generation: u64,
    chain: Vec<CertificateDer<'static>>,
}

#[derive(Clone, Copy, Debug)]
pub(super) enum MembershipError {
    Unavailable,
    Changed,
}

impl Enrollments {
    pub(super) fn open(
        file: PathBuf,
        provider: Arc<CryptoProvider>,
        state: Arc<ReceiverState>,
        require_leaf_pins: bool,
    ) -> Result<Self, MembershipError> {
        if !file.is_absolute() {
            return Err(MembershipError::Unavailable);
        }
        let enrollments = Self {
            file,
            provider,
            state,
            require_leaf_pins,
            active: Mutex::new(None),
        };
        enrollments.refresh()?;
        Ok(enrollments)
    }

    pub(super) fn refresh(&self) -> Result<(), MembershipError> {
        self.with_fresh(|_, _| Ok(()))
    }

    fn with_fresh<T>(
        &self,
        action: impl FnOnce(&Snapshot, UnixTime) -> Result<T, MembershipError>,
    ) -> Result<T, MembershipError> {
        let mut active = self
            .active
            .lock()
            .map_err(|_| MembershipError::Unavailable)?;
        let mut encoded = Vec::new();
        File::open(&self.file)
            .map_err(|_| MembershipError::Unavailable)?
            .take((MAX_IPC_BYTES + 1) as u64)
            .read_to_end(&mut encoded)
            .map_err(|_| MembershipError::Unavailable)?;
        if encoded.len() > MAX_IPC_BYTES {
            return Err(MembershipError::Unavailable);
        }
        if active
            .as_ref()
            .is_none_or(|snapshot| encoded != snapshot.encoded)
        {
            *active = Some(self.apply(encoded, active.as_ref())?);
        }
        let snapshot = active.as_ref().ok_or(MembershipError::Unavailable)?;
        self.state
            .check_floor(snapshot.revision)
            .map_err(|_| MembershipError::Unavailable)?;
        let now = UnixTime::now();
        if now.as_secs() >= snapshot.valid_until_unix || Instant::now() >= snapshot.deadline {
            return Err(MembershipError::Unavailable);
        }
        action(snapshot, now)
    }

    fn apply(
        &self,
        encoded: Vec<u8>,
        previous: Option<&Snapshot>,
    ) -> Result<Snapshot, MembershipError> {
        let input: EnrollmentFile =
            serde_json::from_slice(&encoded).map_err(|_| MembershipError::Unavailable)?;
        if input.revision == 0
            || previous.is_some_and(|prior| input.revision <= prior.revision.number)
        {
            return Err(MembershipError::Unavailable);
        }
        let now = UnixTime::now().as_secs();
        let lease = input
            .valid_until_unix
            .checked_sub(now)
            .filter(|lease| (1..=MAX_LEASE_SECONDS).contains(lease))
            .ok_or(MembershipError::Unavailable)?;
        let deadline = Instant::now() + Duration::from_secs(lease);
        let mut peers = HashMap::new();
        for peer in input.peers {
            if !valid_did(&peer.agent_did)
                || !valid_workload_uri(&peer.workload_uri)
                || peers.contains_key(&peer.workload_uri)
                || (self.require_leaf_pins && !peer.leaf_sha384.configured())
            {
                return Err(MembershipError::Unavailable);
            }
            let roots =
                Arc::new(load_roots(&peer.trust_bundle).map_err(|_| MembershipError::Unavailable)?);
            let enrolled = match previous.and_then(|prior| prior.peers.get(&peer.workload_uri)) {
                Some(prior)
                    if prior.agent_did == peer.agent_did
                        && prior.roots.roots == roots.roots
                        && prior.leaf_sha384 == peer.leaf_sha384 =>
                {
                    prior.clone()
                }
                _ => {
                    let verifier = WebPkiClientVerifier::builder_with_provider(
                        roots.clone(),
                        self.provider.clone(),
                    )
                    .build()
                    .map_err(|_| MembershipError::Unavailable)?;
                    EnrolledPeer {
                        agent_did: peer.agent_did,
                        generation: input.revision,
                        roots,
                        leaf_sha384: peer.leaf_sha384,
                        verifier,
                    }
                }
            };
            peers.insert(peer.workload_uri, enrolled);
        }
        let revision = EnrollmentRevision {
            number: input.revision,
            fingerprint: snapshot_fingerprint(&encoded, &peers),
        };
        if UnixTime::now().as_secs() >= input.valid_until_unix || Instant::now() >= deadline {
            return Err(MembershipError::Unavailable);
        }
        self.state
            .record_enrollment(revision)
            .map_err(|_| MembershipError::Unavailable)?;
        let applied_at = UnixTime::now().as_secs();
        if applied_at >= input.valid_until_unix || Instant::now() >= deadline {
            return Err(MembershipError::Unavailable);
        }
        let _ = writeln!(
            io::stderr().lock(),
            "{}",
            serde_json::json!({
                "status": "enrollment_applied", "revision": input.revision,
                "profile": PROFILE,
                "publication_sha384": fingerprint_hex(digest(&SHA384, &encoded).as_ref()),
                "enrollment_sha384": fingerprint_hex(&revision.fingerprint),
                "applied_at_unix": applied_at, "valid_until_unix": input.valid_until_unix,
            })
        );
        Ok(Snapshot {
            revision,
            valid_until_unix: input.valid_until_unix,
            deadline,
            encoded,
            peers,
        })
    }

    pub(super) fn authenticated_peer(
        &self,
        state: &CommonState,
    ) -> Result<AuthenticatedPeer, MembershipError> {
        let uri = session_identity(state).map_err(|_| MembershipError::Changed)?;
        let chain = state.peer_certificates().ok_or(MembershipError::Changed)?;
        self.with_fresh(|snapshot, now| {
            let peer = snapshot.peers.get(uri).ok_or(MembershipError::Changed)?;
            verify_chain(peer, chain, now)?;
            Ok(AuthenticatedPeer {
                agent_did: peer.agent_did.clone(),
                workload_uri: uri.to_owned(),
                generation: peer.generation,
                chain: chain.to_vec(),
            })
        })
    }

    pub(super) fn authorize(
        &self,
        identity: &AuthenticatedPeer,
    ) -> Result<EnrollmentRevision, MembershipError> {
        self.with_fresh(|snapshot, now| {
            let peer = snapshot
                .peers
                .get(&identity.workload_uri)
                .ok_or(MembershipError::Changed)?;
            if identity.generation != peer.generation {
                return Err(MembershipError::Changed);
            }
            verify_chain(peer, &identity.chain, now)?;
            Ok(snapshot.revision)
        })
    }
}

fn snapshot_fingerprint(encoded: &[u8], peers: &HashMap<String, EnrolledPeer>) -> [u8; 48] {
    let mut digest = Context::new(&SHA384);
    digest.update(b"nexus-a2a-pq/1 enrollment snapshot");
    hash_field(&mut digest, encoded);
    let mut ordered: Vec<_> = peers.iter().collect();
    ordered.sort_unstable_by_key(|(uri, _)| *uri);
    for (uri, peer) in ordered {
        hash_field(&mut digest, uri.as_bytes());
        digest.update(&(peer.roots.roots.len() as u64).to_be_bytes());
        for root in &peer.roots.roots {
            hash_field(&mut digest, root.subject.as_ref());
            hash_field(&mut digest, root.subject_public_key_info.as_ref());
            match &root.name_constraints {
                Some(constraints) => {
                    digest.update(&[1]);
                    hash_field(&mut digest, constraints.as_ref());
                }
                None => digest.update(&[0]),
            }
        }
    }
    let mut fingerprint = [0; 48];
    fingerprint.copy_from_slice(digest.finish().as_ref());
    fingerprint
}

fn verify_chain(
    peer: &EnrolledPeer,
    chain: &[CertificateDer<'_>],
    now: UnixTime,
) -> Result<(), MembershipError> {
    let (leaf, intermediates) = chain.split_first().ok_or(MembershipError::Changed)?;
    if !peer.leaf_sha384.allows(leaf) {
        return Err(MembershipError::Changed);
    }
    peer.verifier
        .verify_client_cert(leaf, intermediates, now)
        .map_err(|_| MembershipError::Changed)?;
    Ok(())
}

impl ClientCertVerifier for Enrollments {
    fn root_hint_subjects(&self) -> &[DistinguishedName] {
        &[]
    }

    fn verify_client_cert(
        &self,
        leaf: &CertificateDer<'_>,
        intermediates: &[CertificateDer<'_>],
        now: UnixTime,
    ) -> Result<ClientCertVerified, Error> {
        let uri = presented_workload_uri(leaf, intermediates)
            .map_err(|_| Error::InvalidCertificate(CertificateError::BadEncoding))?;
        // Keep the verifier for the selected snapshot alive through certificate path verification.
        let verifier = self
            .with_fresh(|snapshot, _| {
                snapshot
                    .peers
                    .get(uri)
                    .filter(|peer| peer.leaf_sha384.allows(leaf))
                    .map(|peer| peer.verifier.clone())
                    .ok_or(MembershipError::Changed)
            })
            .map_err(|_| Error::InvalidCertificate(CertificateError::UnknownIssuer))?;
        verifier.verify_client_cert(leaf, intermediates, now)
    }

    fn verify_tls12_signature(
        &self,
        _: &[u8],
        _: &CertificateDer<'_>,
        _: &DigitallySignedStruct,
    ) -> Result<HandshakeSignatureValid, Error> {
        Err(Error::General(
            "TLS version is outside the protected profile".into(),
        ))
    }

    fn verify_tls13_signature(
        &self,
        message: &[u8],
        cert: &CertificateDer<'_>,
        signature: &DigitallySignedStruct,
    ) -> Result<HandshakeSignatureValid, Error> {
        verify_tls13_signature(
            message,
            cert,
            signature,
            &self.provider.signature_verification_algorithms,
        )
    }

    fn supported_verify_schemes(&self) -> Vec<SignatureScheme> {
        self.provider
            .signature_verification_algorithms
            .supported_schemes()
    }
}
