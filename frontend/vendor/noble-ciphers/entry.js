// AES-GCM alone, with the browser's own byte layout (the tag after the ciphertext), so what one seals the other opens.
import { gcm } from "@noble/ciphers/aes.js";

window.tabSeal = {
  seal: (key, iv, bytes) => gcm(key, iv).encrypt(bytes),
  open: (key, iv, box) => gcm(key, iv).decrypt(box),
};
