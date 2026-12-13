import { copyFile, mkdir } from "node:fs/promises";

const destination = new URL("../public/vendor/", import.meta.url);
const marked = new URL(import.meta.resolve("marked"));
await mkdir(destination, { recursive: true });
await copyFile(marked, new URL("marked.js", destination));
await copyFile(new URL("../LICENSE", marked), new URL("marked-LICENSE.txt", destination));
