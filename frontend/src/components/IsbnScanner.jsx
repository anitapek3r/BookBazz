import { Html5Qrcode, Html5QrcodeSupportedFormats } from "html5-qrcode";
import { useEffect, useRef, useState } from "react";
import api, { errorMessage } from "../api/client";
import Modal from "./Modal";
import { translate as t } from "../i18n";

const SCANNER_ID = "isbn-scanner-view";
const FORMATS = [Html5QrcodeSupportedFormats.EAN_13];

/**
 * Find a book by its barcode (ISBN). Three ways, so it works on any device:
 *   1. scan with the camera (phones, laptops with a webcam)
 *   2. upload a photo of the barcode
 *   3. type the ISBN
 * On success calls onFound(book) with the /api/isbn/ result (title, author, genre_ids, ...).
 */
export default function IsbnScanner({ open, onClose, onFound }) {
  const [mode, setMode] = useState("camera"); // "camera" | "type"
  const [typed, setTyped] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [noCamera, setNoCamera] = useState(false);
  const scanner = useRef(null);
  const handled = useRef(false);

  async function stopCamera() {
    const s = scanner.current;
    scanner.current = null;
    if (!s) return;
    try {
      if (s.isScanning) await s.stop();
      s.clear();
    } catch {
      /* already stopped */
    }
  }

  async function lookup(code) {
    setBusy(true);
    setError("");
    setStatus(t("Looking up {isbn}…", { isbn: code }));
    try {
      const res = await api.get(`/isbn/${encodeURIComponent(code)}/`);
      await stopCamera();
      onFound(res.data);
      onClose();
    } catch (err) {
      handled.current = false; // allow scanning again
      setStatus("");
      setError(errorMessage(err, t("Couldn't look up this ISBN.")));
    } finally {
      setBusy(false);
    }
  }

  // Start the camera when the modal opens in camera mode; stop it when closing or switching.
  useEffect(() => {
    if (!open || mode !== "camera") return undefined;
    let cancelled = false;
    handled.current = false;
    setError("");
    setStatus(t("Starting the camera…"));
    const s = new Html5Qrcode(SCANNER_ID, { formatsToSupport: FORMATS, verbose: false });
    scanner.current = s;
    s.start(
      { facingMode: "environment" },
      { fps: 10, qrbox: { width: 260, height: 130 } },
      (text) => {
        if (handled.current) return;
        handled.current = true;
        lookup(text);
      },
      () => {}, // "no barcode in this frame" — ignore
    )
      .then(() => !cancelled && setStatus(t("Point the camera at the barcode on the back of the book.")))
      .catch(() => {
        if (cancelled) return;
        setNoCamera(true);
        setStatus("");
        setError(t("No camera available. Upload a photo of the barcode or type the ISBN instead."));
      });
    return () => {
      cancelled = true;
      stopCamera();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, mode]);

  async function scanPhoto(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setError("");
    await stopCamera();
    const s = new Html5Qrcode(SCANNER_ID + "-file", { formatsToSupport: FORMATS, verbose: false });
    try {
      const text = await s.scanFile(file, false);
      lookup(text);
    } catch {
      setError(t("No barcode found in that photo. Try a sharper, closer photo, or type the ISBN."));
    } finally {
      s.clear();
    }
  }

  function close() {
    stopCamera();
    setError("");
    setStatus("");
    setTyped("");
    onClose();
  }

  return (
    <Modal open={open} onClose={close} title={t("Find a book by its barcode")}>
      <div className="scanner-tabs" role="tablist">
        <button type="button" role="tab" aria-selected={mode === "camera"} onClick={() => setMode("camera")}>
          {t("Scan")}
        </button>
        <button type="button" role="tab" aria-selected={mode === "type"} onClick={() => setMode("type")}>
          {t("Type the ISBN")}
        </button>
      </div>

      {mode === "camera" ? (
        <>
          <div id={SCANNER_ID} className="scanner-view" hidden={noCamera} />
          <div id={SCANNER_ID + "-file"} hidden />
          <label className="btn btn-small scanner-upload">
            {t("Upload a photo of the barcode")}
            <input type="file" accept="image/*" onChange={scanPhoto} hidden />
          </label>
        </>
      ) : (
        <form
          className="scanner-type"
          onSubmit={(e) => {
            e.preventDefault();
            if (typed.trim()) lookup(typed.trim());
          }}
        >
          <div className="field">
            <label htmlFor="isbn-typed">{t("ISBN (10 or 13 digits, on the back cover)")}</label>
            <input
              id="isbn-typed"
              type="text"
              inputMode="numeric"
              autoComplete="off"
              placeholder="978-0-261-10221-7"
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={busy || !typed.trim()}>
            {t("Look up")}
          </button>
        </form>
      )}

      {status && (
        <p className="muted" role="status">
          {status}
        </p>
      )}
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
    </Modal>
  );
}
