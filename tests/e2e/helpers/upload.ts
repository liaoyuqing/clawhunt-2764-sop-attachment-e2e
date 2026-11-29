/**
 * Upload helper plus a byte-level sha256 tool.
 *
 * The fixture is committed to the repo and its digest is pinned in the spec as a
 * constant, so AC2 compares the server's download against a value that is known
 * before the run rather than against something computed from the same bytes.
 */
import * as crypto from "crypto";
import * as fs from "fs";
import * as path from "path";

export const GIFT_JPEG_PATH = path.resolve(
  process.cwd(),
  "tests",
  "fixtures",
  "gift-package-200k.jpg",
);

export const GIFT_JPEG_SHA256 =
  "95ac562af16453886c3ba90bc398bcc384076f584ef24773c92a7947b905704a";
export const GIFT_JPEG_SIZE = 205265;

export function sha256File(filePath: string): string {
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

export function sha256Bytes(data: Buffer): string {
  return crypto.createHash("sha256").update(data).digest("hex");
}

export async function attachGiftPhoto(page: import("@playwright/test").Page, seq: number): Promise<void> {
  await page.getByTestId(`file-input-${seq}`).setInputFiles(GIFT_JPEG_PATH);
}
