use rustls::client::{
    ResolvesClientCert, WebPkiServerVerifier,
    danger::{HandshakeSignatureValid, ServerCertVerified, ServerCertVerifier},
};
use rustls::crypto::{
    CryptoProvider,
    aws_lc_rs::{default_provider, kx_group::X25519MLKEM768},
};
use rustls::pki_types::{CertificateDer, PrivateKeyDer, ServerName, UnixTime, pem::PemObject};
use rustls::sign::CertifiedKey;
use rustls::{
    CertificateError, CipherSuite, ClientConfig, CommonState, DigitallySignedStruct, Error,
    HandshakeKind, NamedGroup, ProtocolVersion, RootCertStore, ServerConfig, SignatureScheme,
};
use serde::Serialize;
use std::path::{Path, PathBuf};
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};
use x509_parser::{parse_x509_certificate, prelude::GeneralName, x509::AlgorithmIdentifier};

use super::Exchange;
use super::credentials::LeafPins;
use super::enrollment::Enrollments;
use super::state::ReceiverState;

const MLDSA65: &str = "2.16.840.1.101.3.4.3.18";
const HTTP1: &[u8] = b"http/1.1";

#[derive(Clone, Copy, Serialize)]
#[serde(rename_all = "snake_case")]
pub(super) enum Direction {
    Inbound,
    Outbound,
}

#[derive(Clone, Copy, Serialize)]
pub(super) struct Observation {
    direction: Direction,
    protocol: &'static str,
    key_exchange_group: &'static str,
    cipher_suite: &'static str,
    alpn: &'static str,
    handshake: &'static str,
    peer_leaf_public_key: &'static str,
}

impl Observation {
    // Call only after the session and its enrolled peer have passed verification.
    pub(super) fn from_verified(
        state: &CommonState,
        direction: Direction,
    ) -> Result<Self, &'static str> {
        let cipher_suite = match state.negotiated_cipher_suite().map(|suite| suite.suite()) {
            Some(CipherSuite::TLS13_AES_256_GCM_SHA384) => "TLS_AES_256_GCM_SHA384",
            Some(CipherSuite::TLS13_AES_128_GCM_SHA256) => "TLS_AES_128_GCM_SHA256",
            Some(CipherSuite::TLS13_CHACHA20_POLY1305_SHA256) => "TLS_CHACHA20_POLY1305_SHA256",
            _ => return Err("handshake_rejected"),
        };
        Ok(Self {
            direction,
            protocol: "TLS 1.3",
            key_exchange_group: "X25519MLKEM768",
            cipher_suite,
            alpn: "http/1.1",
            handshake: "full",
            peer_leaf_public_key: "ML-DSA-65",
        })
    }
}

#[derive(Debug)]
struct EnrolledServer {
    webpki: Arc<WebPkiServerVerifier>,
    workload_uri: String,
    pins: LeafPins,
}

impl ServerCertVerifier for EnrolledServer {
    fn verify_server_cert(
        &self,
        leaf: &CertificateDer<'_>,
        intermediates: &[CertificateDer<'_>],
        server_name: &ServerName<'_>,
        ocsp_response: &[u8],
        now: UnixTime,
    ) -> Result<ServerCertVerified, Error> {
        if presented_workload_uri(leaf, intermediates) != Ok(self.workload_uri.as_str())
            || !self.pins.allows(leaf)
        {
            return Err(Error::InvalidCertificate(
                CertificateError::ApplicationVerificationFailure,
            ));
        }
        self.webpki
            .verify_server_cert(leaf, intermediates, server_name, ocsp_response, now)
    }

    fn verify_tls12_signature(
        &self,
        message: &[u8],
        cert: &CertificateDer<'_>,
        signature: &DigitallySignedStruct,
    ) -> Result<HandshakeSignatureValid, Error> {
        self.webpki.verify_tls12_signature(message, cert, signature)
    }

    fn verify_tls13_signature(
        &self,
        message: &[u8],
        cert: &CertificateDer<'_>,
        signature: &DigitallySignedStruct,
    ) -> Result<HandshakeSignatureValid, Error> {
        self.webpki.verify_tls13_signature(message, cert, signature)
    }

    fn supported_verify_schemes(&self) -> Vec<SignatureScheme> {
        self.webpki.supported_verify_schemes()
    }
}

#[derive(Debug)]
pub(super) struct ClientAuth {
    resolver: Arc<dyn ResolvesClientCert>,
    selected: AtomicBool,
}

impl ClientAuth {
    pub(super) fn selected(&self) -> bool {
        self.selected.load(Ordering::Relaxed)
    }
}

impl ResolvesClientCert for ClientAuth {
    fn resolve(&self, roots: &[&[u8]], schemes: &[SignatureScheme]) -> Option<Arc<CertifiedKey>> {
        if !schemes.contains(&SignatureScheme::ML_DSA_65) {
            return None;
        }
        let certificate = self
            .resolver
            .resolve(roots, &[SignatureScheme::ML_DSA_65])?;
        self.selected.store(true, Ordering::Relaxed);
        Some(certificate)
    }

    fn has_certs(&self) -> bool {
        self.resolver.has_certs()
    }
}

pub(super) fn client_config(
    request: &Exchange,
    roots: RootCertStore,
) -> Result<(Arc<ClientConfig>, Arc<ClientAuth>), &'static str> {
    let provider = strict_provider()?;
    let webpki = WebPkiServerVerifier::builder_with_provider(Arc::new(roots), provider.clone())
        .build()
        .map_err(|_| "invalid_configuration")?;
    let (chain, key) = load_local_identity(
        &request.certificate_chain,
        &request.private_key,
        &request.local_uri,
    )?;
    let mut config = ClientConfig::builder_with_provider(provider)
        .with_protocol_versions(&[&rustls::version::TLS13])
        .map_err(|_| "invalid_configuration")?
        .dangerous()
        .with_custom_certificate_verifier(Arc::new(EnrolledServer {
            webpki,
            workload_uri: request.peer_uri.clone(),
            pins: request.leaf_sha384.clone(),
        }))
        .with_client_auth_cert(chain, key)
        .map_err(|_| "invalid_configuration")?;
    config.alpn_protocols = vec![HTTP1.to_vec()];
    config.resumption = rustls::client::Resumption::disabled();
    config.enable_early_data = false;
    let client_auth = Arc::new(ClientAuth {
        resolver: config.client_auth_cert_resolver,
        selected: AtomicBool::new(false),
    });
    config.client_auth_cert_resolver = client_auth.clone();
    Ok((Arc::new(config), client_auth))
}

fn strict_provider() -> Result<Arc<CryptoProvider>, &'static str> {
    let mut provider = default_provider();
    provider.kx_groups = vec![X25519MLKEM768];
    let algorithms = &mut provider.signature_verification_algorithms;
    let entry = algorithms
        .mapping
        .iter()
        .find(|(scheme, _)| *scheme == SignatureScheme::ML_DSA_65)
        .ok_or("invalid_configuration")?;
    algorithms.all = entry.1;
    algorithms.mapping = std::slice::from_ref(entry);
    Ok(Arc::new(provider))
}

pub(super) fn load_roots(path: &Path) -> Result<RootCertStore, &'static str> {
    if !path.is_absolute() {
        return Err("invalid_configuration");
    }
    let anchors = CertificateDer::pem_file_iter(path).map_err(|_| "invalid_configuration")?;
    root_store(anchors)
}

pub(super) fn roots_from_pem(pem: &[u8]) -> Result<RootCertStore, &'static str> {
    root_store(CertificateDer::pem_slice_iter(pem))
}

fn root_store(
    anchors: impl Iterator<Item = Result<CertificateDer<'static>, rustls::pki_types::pem::Error>>,
) -> Result<RootCertStore, &'static str> {
    let mut roots = RootCertStore::empty();
    for anchor in anchors {
        let anchor = anchor.map_err(|_| "invalid_configuration")?;
        let parsed = parse_mldsa_certificate(&anchor).map_err(|_| "invalid_configuration")?;
        if !parsed.is_ca() {
            return Err("invalid_configuration");
        }
        roots.add(anchor).map_err(|_| "invalid_configuration")?;
    }
    if roots.is_empty() {
        return Err("invalid_configuration");
    }
    Ok(roots)
}

fn load_local_identity(
    certificate_chain: &Path,
    private_key: &Path,
    expected_uri: &str,
) -> Result<(Vec<CertificateDer<'static>>, PrivateKeyDer<'static>), &'static str> {
    if !certificate_chain.is_absolute()
        || !private_key.is_absolute()
        || !valid_workload_uri(expected_uri)
    {
        return Err("invalid_configuration");
    }
    let chain = CertificateDer::pem_file_iter(certificate_chain)
        .map_err(|_| "invalid_configuration")?
        .collect::<Result<Vec<_>, _>>()
        .map_err(|_| "invalid_configuration")?;
    let (leaf, intermediates) = chain.split_first().ok_or("invalid_configuration")?;
    if presented_workload_uri(leaf, intermediates) != Ok(expected_uri) {
        return Err("invalid_configuration");
    }
    let key = PrivateKeyDer::from_pem_file(private_key).map_err(|_| "invalid_configuration")?;
    Ok((chain, key))
}

pub(super) fn server_config(
    local_uri: &str,
    certificate_chain: &Path,
    private_key: &Path,
    enrollment_file: PathBuf,
    state: Arc<ReceiverState>,
    require_leaf_pins: bool,
) -> Result<(Arc<ServerConfig>, Arc<Enrollments>), &'static str> {
    let provider = strict_provider()?;
    let (chain, key) = load_local_identity(certificate_chain, private_key, local_uri)?;
    let enrolled = Arc::new(
        Enrollments::open(enrollment_file, provider.clone(), state, require_leaf_pins)
            .map_err(|_| "enrollment_unavailable")?,
    );
    let mut config = ServerConfig::builder_with_provider(provider)
        .with_protocol_versions(&[&rustls::version::TLS13])
        .map_err(|_| "invalid_configuration")?
        .with_client_cert_verifier(enrolled.clone())
        .with_single_cert(chain, key)
        .map_err(|_| "invalid_configuration")?;
    config.alpn_protocols = vec![HTTP1.to_vec()];
    config.send_tls13_tickets = 0;
    config.max_early_data_size = 0;
    config.session_storage = Arc::new(rustls::server::NoServerSessionStorage {});
    Ok((Arc::new(config), enrolled))
}

pub(super) fn valid_did(value: &str) -> bool {
    value.starts_with("did:") && value.len() > 4 && !value.chars().any(char::is_whitespace)
}

pub(super) fn valid_workload_uri(uri: &str) -> bool {
    // SPIFFE workload IDs use a nonempty lower-case trust domain and a non-root path.
    uri.strip_prefix("spiffe://")
        .and_then(|value| value.split_once('/'))
        .is_some_and(|(domain, path)| {
            !domain.is_empty()
                && domain.bytes().all(|c| {
                    c.is_ascii_lowercase() || c.is_ascii_digit() || matches!(c, b'.' | b'-' | b'_')
                })
                && path.split('/').all(|part| {
                    !part.is_empty()
                        && !matches!(part, "." | "..")
                        && part
                            .bytes()
                            .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'.' | b'-' | b'_'))
                })
        })
}

pub(super) fn verify_peer(
    state: &CommonState,
    expected_uri: &str,
    pins: &super::credentials::LeafPins,
) -> Result<(), &'static str> {
    if session_identity(state)? != expected_uri {
        return Err("handshake_rejected");
    }
    let leaf = peer_leaf(state)?;
    if !pins.allows(leaf) {
        return Err("handshake_rejected");
    }
    Ok(())
}

pub(super) fn session_identity(state: &CommonState) -> Result<&str, &'static str> {
    if state.protocol_version() != Some(ProtocolVersion::TLSv1_3)
        || state
            .negotiated_key_exchange_group()
            .map(|group| group.name())
            != Some(NamedGroup::X25519MLKEM768)
        || state.handshake_kind() != Some(HandshakeKind::Full)
        || state.alpn_protocol() != Some(HTTP1)
    {
        return Err("handshake_rejected");
    }
    workload_uri(peer_leaf(state)?)
}

fn peer_leaf(state: &CommonState) -> Result<&CertificateDer<'static>, &'static str> {
    state
        .peer_certificates()
        .and_then(|chain| chain.first())
        .ok_or("handshake_rejected")
}

fn parse_mldsa_certificate<'a>(
    der: &'a CertificateDer<'_>,
) -> Result<x509_parser::certificate::X509Certificate<'a>, &'static str> {
    let (rest, cert) = parse_x509_certificate(der.as_ref()).map_err(|_| "handshake_rejected")?;
    if !rest.is_empty() || !mldsa65_algorithm(&cert.public_key().algorithm) {
        return Err("handshake_rejected");
    }
    Ok(cert)
}

fn mldsa65_algorithm(identifier: &AlgorithmIdentifier<'_>) -> bool {
    identifier.algorithm.to_id_string() == MLDSA65 && identifier.parameters.is_none()
}

fn parse_presented_certificate<'a>(
    der: &'a CertificateDer<'_>,
) -> Result<x509_parser::certificate::X509Certificate<'a>, &'static str> {
    let cert = parse_mldsa_certificate(der)?;
    if !mldsa65_algorithm(&cert.signature_algorithm)
        || !mldsa65_algorithm(&cert.tbs_certificate.signature)
    {
        return Err("handshake_rejected");
    }
    Ok(cert)
}

pub(super) fn presented_workload_uri<'a>(
    leaf: &'a CertificateDer<'_>,
    intermediates: &[CertificateDer<'_>],
) -> Result<&'a str, &'static str> {
    let uri = workload_uri(leaf)?;
    for certificate in intermediates {
        if !parse_presented_certificate(certificate)?.is_ca() {
            return Err("handshake_rejected");
        }
    }
    Ok(uri)
}

fn workload_uri<'a>(der: &'a CertificateDer<'_>) -> Result<&'a str, &'static str> {
    let cert = parse_presented_certificate(der)?;
    if cert.is_ca() {
        return Err("handshake_rejected");
    }
    let san = cert
        .subject_alternative_name()
        .map_err(|_| "handshake_rejected")?
        .ok_or("handshake_rejected")?;
    let names = &san.value.general_names;
    if names
        .iter()
        .any(|name| matches!(name, GeneralName::Invalid(..)))
    {
        return Err("handshake_rejected");
    }
    let mut uris = names.iter().filter_map(|name| match name {
        GeneralName::URI(uri) => Some(*uri),
        _ => None,
    });
    let uri = uris.next().ok_or("handshake_rejected")?;
    if uris.next().is_some() || !valid_workload_uri(uri) {
        return Err("handshake_rejected");
    }
    Ok(uri)
}
