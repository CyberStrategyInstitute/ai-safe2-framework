use aws_lc_rs::digest::{SHA384, digest};
use rustls::pki_types::CertificateDer;
use serde::{Deserialize, Deserializer, de};

const PIN_BYTES: usize = 48;
const MAX_PINS: usize = 8;

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub(super) struct LeafPins(Vec<u8>);

impl LeafPins {
    pub(super) fn configured(&self) -> bool {
        !self.0.is_empty()
    }

    pub(super) fn allows(&self, leaf: &CertificateDer<'_>) -> bool {
        if !self.configured() {
            return true;
        }
        let fingerprint = digest(&SHA384, leaf.as_ref());
        self.0
            .as_chunks::<PIN_BYTES>()
            .0
            .iter()
            .any(|pin| pin.as_slice() == fingerprint.as_ref())
    }

    pub(super) fn stored(&self) -> Option<&[u8]> {
        self.configured().then_some(self.0.as_slice())
    }

    pub(super) fn from_storage(value: Option<Vec<u8>>) -> Option<Self> {
        match value {
            Some(pins)
                if (PIN_BYTES..=PIN_BYTES * MAX_PINS).contains(&pins.len())
                    && pins.len().is_multiple_of(PIN_BYTES) =>
            {
                Some(Self(pins))
            }
            Some(_) => None,
            None => Some(Self::default()),
        }
    }
}

impl<'de> Deserialize<'de> for LeafPins {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let hex = Vec::<String>::deserialize(deserializer)?;
        if !(1..=MAX_PINS).contains(&hex.len()) {
            return Err(de::Error::custom(
                "leaf_sha384 requires one to eight fingerprints",
            ));
        }
        let mut pins = Vec::with_capacity(hex.len());

        for value in hex {
            let bytes = value.as_bytes();
            if bytes.len() != 2 * PIN_BYTES || !bytes.iter().all(u8::is_ascii_hexdigit) {
                return Err(de::Error::custom(
                    "leaf_sha384 requires 96 hex digits per fingerprint",
                ));
            }
            let mut pin = [0; PIN_BYTES];
            for (index, pair) in bytes.as_chunks::<2>().0.iter().enumerate() {
                pin[index] = (nibble(pair[0]) << 4) | nibble(pair[1]);
            }
            pins.push(pin);
        }
        pins.sort_unstable();
        if pins.windows(2).any(|pair| pair[0] == pair[1]) {
            return Err(de::Error::custom(
                "leaf_sha384 fingerprints must be distinct",
            ));
        }
        Ok(Self(pins.into_iter().flatten().collect()))
    }
}

fn nibble(byte: u8) -> u8 {
    if byte.is_ascii_digit() {
        byte - b'0'
    } else {
        byte.to_ascii_lowercase() - b'a' + 10
    }
}
