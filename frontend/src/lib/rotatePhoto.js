const MAX_SIDE = 2400; // big enough for every screen, and keeps the turned photo under the 5 MB limit

/** A copy of an image file turned by 0/90/180/270 degrees to the right. Always turn the original, so quality stays. */
export async function rotatePhoto(file, degrees) {
  if (degrees % 360 === 0) return file;
  const bitmap = await createImageBitmap(file); // also applies the phone's own "this side up" note
  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const width = Math.round(bitmap.width * scale);
  const height = Math.round(bitmap.height * scale);
  const sideways = degrees % 180 !== 0;

  const canvas = document.createElement("canvas");
  canvas.width = sideways ? height : width;
  canvas.height = sideways ? width : height;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fff"; // see-through PNGs: JPEG has no transparency
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.translate(canvas.width / 2, canvas.height / 2);
  ctx.rotate((degrees * Math.PI) / 180);
  ctx.drawImage(bitmap, -width / 2, -height / 2, width, height);
  bitmap.close();

  const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
  if (!blob) throw new Error("The browser couldn't save the turned photo");
  return new File([blob], `${file.name.replace(/\.[^.]+$/, "")}.jpg`, { type: "image/jpeg" });
}
