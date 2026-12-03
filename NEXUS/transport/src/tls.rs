use rustls::client::ResolvesClientCert;
use rustls::crypto::aws_lc_rs::{default_provider, kx_group::X25519MLKEM768};
use rustls::pki_types::{CertificateDer, PrivateKeyDer, pem::PemObject};
use rustls::sign::CertifiedKey;
use rustls::{
    ClientConfig, CommonState, HandshakeKind, NamedGroup, ProtocolVersion, RootCertStore,
    SignatureScheme,
};
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};
use x509_parser::{parse_x509_certificate, prelude::GeneralName};

use super::Exchange;

const MLDSA65: &str = "2.16.840.1.101.3.4.3.18";
const HTTP1: &[u8] = b"http/1.1";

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
) -> Result<(Arc<ClientConfig>, Arc<ClientAuth>), &'static str> {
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

    let mut roots = RootCertStore::empty();
    let anchors = CertificateDer::pem_file_iter(&request.trust_bundle)
        .map_err(|_| "invalid_configuration")?;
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
    let chain = CertificateDer::pem_file_iter(&request.certificate_chain)
        .map_err(|_| "invalid_configuration")?
        .collect::<Result<Vec<_>, _>>()
        .map_err(|_| "invalid_configuration")?;
    check_workload(
        chain.first().ok_or("invalid_configuration")?,
        &request.local_uri,
    )
    .map_err(|_| "invalid_configuration")?;
    let key =
        PrivateKeyDer::from_pem_file(&request.private_key).map_err(|_| "invalid_configuration")?;
    let mut config = ClientConfig::builder_with_provider(Arc::new(provider))
        .with_protocol_versions(&[&rustls::version::TLS13])
        .map_err(|_| "invalid_configuration")?
        .with_root_certificates(roots)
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

pub(super) fn verify_peer(state: &CommonState, expected_uri: &str) -> Result<(), &'static str> {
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
    let leaf = state
        .peer_certificates()
        .and_then(|chain| chain.first())
        .ok_or("handshake_rejected")?;
    check_workload(leaf, expected_uri)
}

fn parse_mldsa_certificate<'a>(
    der: &'a CertificateDer<'_>,
) -> Result<x509_parser::certificate::X509Certificate<'a>, &'static str> {
    let (rest, cert) = parse_x509_certificate(der.as_ref()).map_err(|_| "handshake_rejected")?;
    if !rest.is_empty() || cert.public_key().algorithm.algorithm.to_id_string() != MLDSA65 {
        return Err("handshake_rejected");
    }
    Ok(cert)
}

fn check_workload(der: &CertificateDer<'_>, expected_uri: &str) -> Result<(), &'static str> {
    let cert = parse_mldsa_certificate(der)?;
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
    if uris.next() != Some(expected_uri) || uris.next().is_some() {
        return Err("handshake_rejected");
    }
    Ok(())
}
