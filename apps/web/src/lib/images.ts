/**
 * Project image helpers (phase 2.5 R10).
 *
 * The image endpoints carry raw bytes, which the JSON-generated client cannot
 * express (`body?: never`), so upload/delete go through plain fetch against the
 * same base URL the generated client uses. `<img>` tags point straight at
 * `projectImageUrl` and let the browser cache (the API sends Cache-Control).
 */

import { env } from "@/env";

const apiBase = env.VITE_API_URL.replace(/\/+$/u, "");

/** The `<img>` src of a project's image. */
export const projectImageUrl = (projectId: string): string =>
  `${apiBase}/api/projects/${projectId}/image`;

const errorFrom = async (response: Response, fallback: string): Promise<Error> => {
  try {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data.detail === "string") {
      return new Error(data.detail);
    }
  } catch {
    // Not a JSON error body — fall through to the generic message.
  }
  return new Error(fallback);
};

/** PUT the raw bytes; the API validates type and size and answers with error codes. */
export const uploadProjectImage = async (projectId: string, blob: Blob): Promise<void> => {
  const response = await fetch(projectImageUrl(projectId), {
    method: "PUT",
    headers: { "Content-Type": blob.type },
    body: blob,
  });
  if (!response.ok) {
    throw await errorFrom(response, "image upload failed");
  }
};

/** DELETE a project's image. */
export const deleteProjectImage = async (projectId: string): Promise<void> => {
  const response = await fetch(projectImageUrl(projectId), { method: "DELETE" });
  if (!response.ok) {
    throw await errorFrom(response, "image delete failed");
  }
};

export const MAX_IMAGE_DIMENSION = 1024;
const QUALITY = 0.85;

/** Pure geometry: fit within `max`, never upscale. Testable without a canvas. */
export const fitDimensions = (
  width: number,
  height: number,
  max: number = MAX_IMAGE_DIMENSION,
): { width: number; height: number } => {
  const scale = Math.min(1, max / Math.max(width, height));
  return {
    width: Math.max(1, Math.round(width * scale)),
    height: Math.max(1, Math.round(height * scale)),
  };
};

/**
 * Downscale an image file in the browser before upload: draw it to a canvas at
 * the fitted size and re-encode as WebP (JPEG where WebP is unavailable). This
 * client-side step is what keeps the stored images small.
 */
export const downscaleImage = async (
  file: File,
  max: number = MAX_IMAGE_DIMENSION,
): Promise<Blob> => {
  const bitmap = await createImageBitmap(file);
  const { width, height } = fitDimensions(bitmap.width, bitmap.height, max);
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  if (context === null) {
    bitmap.close();
    throw new Error("canvas unavailable");
  }
  context.drawImage(bitmap, 0, 0, width, height);
  bitmap.close();
  const encode = (type: string) =>
    new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, type, QUALITY));
  const webp = await encode("image/webp");
  if (webp !== null && webp.type === "image/webp") {
    return webp;
  }
  const jpeg = await encode("image/jpeg");
  if (jpeg === null) {
    throw new Error("image encoding failed");
  }
  return jpeg;
};
