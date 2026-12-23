const SIDE = 512; // the same as the server's (users/pictures.py)

/** The whole short side of the photo, in the middle. x, y = the middle of the chosen square, in the photo's own pixels. */
export const startCrop = ({ width, height }) => ({ x: width / 2, y: height / 2, zoom: 1 });

/** The chosen square's side in the photo's own pixels. */
export const cropSide = ({ width, height }, zoom) => Math.min(width, height) / zoom;

/** The crop with some changes, moved back if it would leave the photo. */
export function moveCrop(photo, crop, changes) {
  const next = { ...crop, ...changes };
  const half = cropSide(photo, next.zoom) / 2;
  return {
    zoom: next.zoom,
    x: Math.min(Math.max(next.x, half), photo.width - half),
    y: Math.min(Math.max(next.y, half), photo.height - half),
  };
}

/** Where the whole photo lies so that a square window shows exactly the crop. */
export function photoStyle(photo, crop) {
  const side = cropSide(photo, crop.zoom);
  const percent = (n) => `${(n / side) * 100}%`;
  return { width: percent(photo.width), left: percent(side / 2 - crop.x), top: percent(side / 2 - crop.y) };
}

/** The chosen square of a loaded <img> as a small JPEG file. */
export async function cutPicture(img, crop) {
  const side = cropSide({ width: img.naturalWidth, height: img.naturalHeight }, crop.zoom);
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = SIDE;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fff"; // see-through PNGs: JPEG has no transparency
  ctx.fillRect(0, 0, SIDE, SIDE);
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(img, crop.x - side / 2, crop.y - side / 2, side, side, 0, 0, SIDE, SIDE);
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.92));
  if (!blob) throw new Error("The browser couldn't cut the photo");
  return new File([blob], "picture.jpg", { type: "image/jpeg" });
}
