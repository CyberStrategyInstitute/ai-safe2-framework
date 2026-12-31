// Offline peer for the signed delegation probe. This is test code for ASCII fixture
// keys and integer values. It creates its own key and receives only public data.
const assert = require("node:assert/strict");
const { createPublicKey, generateKeyPairSync, sign, verify } = require("node:crypto");
const { readFileSync } = require("node:fs");

function canonical(value) {
  if (value === null || typeof value !== "object") {
    return JSON.stringify(value);
  }
  return "{" + Object.keys(value).sort().map(
    (key) => JSON.stringify(key) + ":" + canonical(value[key]),
  ).join(",") + "}";
}

const input = JSON.parse(readFileSync(0, "utf8"));
const encode = (bytes) => Buffer.from(bytes).toString("base64url");
const decode = (value) => Buffer.from(value, "base64url");
const message = encode(canonical(input.header)) + "." + encode(canonical(input.payload));
const [header, payload, signature] = input.python_jws.split(".");
assert.equal(header + "." + payload, message);
const pythonKey = createPublicKey({
  key: decode(input.python_key), type: "spki", format: "der",
});
const bytes = Buffer.from(message, "ascii");
assert(verify(null, bytes, pythonKey, decode(signature)), "Python signature did not verify");

const { publicKey, privateKey } = generateKeyPairSync("ml-dsa-65");
const nodeHeader = { ...input.header, kid: "node-fixture" };
const nodeMessage = encode(canonical(nodeHeader)) + "." + encode(canonical(input.payload));
process.stdout.write(JSON.stringify({
  node_key: encode(publicKey.export({ type: "spki", format: "der" })),
  node_jws: nodeMessage + "." + encode(sign(null, Buffer.from(nodeMessage, "ascii"), privateKey)),
}));
