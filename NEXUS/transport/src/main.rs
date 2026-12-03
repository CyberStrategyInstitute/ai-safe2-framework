use http_body_util::{BodyExt, Full, Limited};
use hyper::body::Bytes;
use hyper::header::{ACCEPT, ACCEPT_ENCODING, CONTENT_TYPE, HOST};
use hyper::{Method, Request, Uri};
use hyper_util::rt::TokioIo;
use rustls::pki_types::ServerName;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::io::{self, Read};
use std::path::PathBuf;
use std::time::Duration;
use tokio::net::TcpStream;
use tokio_rustls::TlsConnector;

mod tls;

const PROFILE: &str = "nexus-a2a-pq/1";
const A2A_MEDIA_TYPE: &str = "application/a2a+json";
const MAX_IPC_BYTES: usize = 2 * 1024 * 1024;
const MAX_RESPONSE_BYTES: usize = 1024 * 1024;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Exchange {
    profile: String,
    endpoint: String,
    peer_uri: String,
    trust_bundle: PathBuf,
    local_uri: String,
    certificate_chain: PathBuf,
    private_key: PathBuf,
    body: Value,
}

#[derive(Serialize)]
#[serde(tag = "status", rename_all = "snake_case")]
enum Reply {
    Ok { profile: &'static str, body: Value },
    Rejected { code: &'static str },
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> io::Result<()> {
    let result = match receive() {
        Ok(request) => tokio::time::timeout(Duration::from_secs(120), exchange(request))
            .await
            .unwrap_or(Err("transport_timeout")),
        Err(code) => Err(code),
    };
    let reply = match result {
        Ok(body) => Reply::Ok {
            profile: PROFILE,
            body,
        },
        Err(code) => Reply::Rejected { code },
    };
    serde_json::to_writer(io::stdout().lock(), &reply).map_err(io::Error::other)
}

fn receive() -> Result<Exchange, &'static str> {
    let mut data = Vec::new();
    io::stdin()
        .lock()
        .take((MAX_IPC_BYTES + 1) as u64)
        .read_to_end(&mut data)
        .map_err(|_| "invalid_configuration")?;
    if data.len() > MAX_IPC_BYTES {
        return Err("message_too_large");
    }
    serde_json::from_slice(&data).map_err(|_| "invalid_configuration")
}

async fn exchange(request: Exchange) -> Result<Value, &'static str> {
    if request.profile != PROFILE || !request.body.is_object() {
        return Err("invalid_configuration");
    }
    let uri = request
        .endpoint
        .parse::<Uri>()
        .map_err(|_| "invalid_configuration")?;
    let authority = uri.authority().ok_or("invalid_configuration")?;
    if uri.scheme_str() != Some("https")
        || authority.as_str().contains('@')
        || uri.query().is_some()
        || !request.certificate_chain.is_absolute()
        || !request.private_key.is_absolute()
        || !request.trust_bundle.is_absolute()
    {
        return Err("invalid_configuration");
    }
    let host = authority.host();
    let host = host
        .strip_prefix('[')
        .and_then(|host| host.strip_suffix(']'))
        .unwrap_or(host);
    let port = authority.port_u16().unwrap_or(443);
    let name = ServerName::try_from(host.to_owned()).map_err(|_| "invalid_configuration")?;
    let (config, client_auth) = tls::client_config(&request)?;
    let connector = TlsConnector::from(config);
    let socket = TcpStream::connect((host, port))
        .await
        .map_err(|_| "peer_unreachable")?;
    let stream = connector
        .connect(name, socket)
        .await
        .map_err(|_| "handshake_rejected")?;
    tls::verify_peer(stream.get_ref().1, &request.peer_uri)?;
    if !client_auth.selected() {
        return Err("handshake_rejected");
    }

    let request = Request::builder()
        .method(Method::POST)
        .uri(uri.path())
        .header(HOST, authority.as_str())
        .header(CONTENT_TYPE, A2A_MEDIA_TYPE)
        .header(ACCEPT, A2A_MEDIA_TYPE)
        .header(ACCEPT_ENCODING, "identity")
        .header("A2A-Version", "1.0")
        .body(Full::new(Bytes::from(
            serde_json::to_vec(&request.body).map_err(|_| "invalid_message")?,
        )))
        .map_err(|_| "invalid_configuration")?;
    let (mut sender, connection) = hyper::client::conn::http1::Builder::new()
        .max_buf_size(32 * 1024)
        .handshake(TokioIo::new(stream))
        .await
        .map_err(|_| "response_rejected")?;
    tokio::spawn(connection);
    let response = sender
        .send_request(request)
        .await
        .map_err(|_| "response_rejected")?;
    let media_type = response
        .headers()
        .get(CONTENT_TYPE)
        .and_then(|value| value.to_str().ok());
    if !response.status().is_success()
        || !media_type.is_some_and(|value| {
            value.split(';').next().is_some_and(|mime| {
                matches!(
                    mime.trim().to_ascii_lowercase().as_str(),
                    A2A_MEDIA_TYPE | "application/json"
                )
            })
        })
    {
        return Err("response_rejected");
    }
    let bytes = Limited::new(response.into_body(), MAX_RESPONSE_BYTES)
        .collect()
        .await
        .map_err(|_| "response_rejected")?
        .to_bytes();
    let body: Value = serde_json::from_slice(&bytes).map_err(|_| "response_rejected")?;
    if !body.is_object() {
        return Err("response_rejected");
    }
    Ok(body)
}
