import { useEffect, useRef, useState } from "react";
import { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { cropSide, cutPicture, moveCrop, photoStyle, startCrop } from "../lib/cropPicture";
import { fillFrom } from "../lib/originFill";
import Icon from "./Icon";
import Modal from "./Modal";
import ProfilePicture from "./ProfilePicture";
import { translate as t } from "../i18n";

const MAX_ZOOM = 4;
const ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

/** On my profile: my picture with a camera button that opens the window to add, change or remove it. */
export default function PictureEditor() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const label = user.picture ? t("Change your profile picture") : t("Add a profile picture");
  return (
    <>
      <button type="button" className="picture-button" onClick={() => setOpen(true)} aria-label={label} title={label}>
        <ProfilePicture src={user.picture} />
        <span className="picture-camera">
          <Icon name="camera" size={18} />
        </span>
      </button>
      <Modal open={open} onClose={() => setOpen(false)} title={t("Profile picture")}>
        <PictureForm onDone={() => setOpen(false)} />
      </Modal>
    </>
  );
}

function PictureForm({ onDone }) {
  const { user, savePicture } = useAuth();
  const [url, setUrl] = useState(""); // the chosen photo, still on this computer
  const [photo, setPhoto] = useState(null); // its {width, height}, once it is loaded
  const [crop, setCrop] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const input = useRef(null);
  const img = useRef(null);

  useEffect(() => () => URL.revokeObjectURL(url), [url]);

  function choose(e) {
    const file = e.target.files[0];
    e.target.value = ""; // choosing the same file again should work
    if (!file) return;
    setError("");
    setPhoto(null);
    setUrl(URL.createObjectURL(file));
  }

  function loaded(e) {
    const size = { width: e.target.naturalWidth, height: e.target.naturalHeight };
    setPhoto(size);
    setCrop(startCrop(size));
  }

  function notAPhoto() {
    setUrl("");
    setError(t("This file isn't a photo we can use. Try a JPG, PNG or WebP photo."));
  }

  async function send(getFile) {
    setBusy(true);
    setError("");
    try {
      await savePicture(await getFile());
      onDone();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <>
      <p className="muted picture-hint">
        {url ? t("Drag the photo to choose what shows in the circle.") : t("Other readers see it next to your name.")}
      </p>
      {url ? (
        <>
          <CropStage photo={photo} crop={crop} setCrop={setCrop}>
            <img
              ref={img}
              src={url}
              alt=""
              draggable="false"
              style={photo ? photoStyle(photo, crop) : { visibility: "hidden" }}
              onLoad={loaded}
              onError={notAPhoto}
            />
          </CropStage>
          <label className="picture-zoom">
            {t("Zoom")}
            <input
              type="range"
              min="1"
              max={MAX_ZOOM}
              step="0.05"
              value={crop?.zoom ?? 1}
              disabled={!photo}
              onChange={(e) => setCrop(moveCrop(photo, crop, { zoom: Number(e.target.value) }))}
            />
          </label>
        </>
      ) : (
        <div className="picture-now">
          <ProfilePicture src={user.picture} />
        </div>
      )}
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <input ref={input} type="file" accept="image/*" hidden onChange={choose} aria-label={t("Choose a photo")} />
      <div className="form-actions">
        {!url && user.picture && (
          <button
            type="button"
            className="btn btn-danger origin-fill fill-red"
            onPointerEnter={fillFrom}
            onPointerDown={fillFrom}
            onClick={() => send(() => null)}
            disabled={busy}
          >
            {t("Remove picture")}
          </button>
        )}
        <button
          type="button"
          className={`btn origin-fill ${url ? "fill-green" : "btn-primary"}`}
          onPointerEnter={fillFrom}
          onPointerDown={fillFrom}
          onClick={() => input.current.click()}
          disabled={busy}
        >
          {url ? t("Another photo") : t("Choose a photo")}
        </button>
        {url && (
          <button
            type="button"
            className="btn btn-primary origin-fill"
            onPointerEnter={fillFrom}
            onPointerDown={fillFrom}
            onClick={() => send(() => cutPicture(img.current, crop))}
            disabled={busy || !photo}
          >
            {busy ? t("One moment…") : t("Save picture")}
          </button>
        )}
      </div>
    </>
  );
}

/** The round window over the photo: drag with the mouse or a finger, or use the arrow keys. */
function CropStage({ photo, crop, setCrop, children }) {
  const drag = useRef(null);

  function down(e) {
    if (!photo) return;
    e.currentTarget.setPointerCapture?.(e.pointerId);
    drag.current = {
      startX: e.clientX,
      startY: e.clientY,
      crop,
      scale: cropSide(photo, crop.zoom) / e.currentTarget.clientWidth,
    };
  }
  function move(e) {
    if (!drag.current) return;
    const { startX, startY, crop: from, scale } = drag.current;
    setCrop(
      moveCrop(photo, from, { x: from.x - (e.clientX - startX) * scale, y: from.y - (e.clientY - startY) * scale }),
    );
  }
  const stop = () => {
    drag.current = null;
  };
  function key(e) {
    const arrow = ARROWS[e.key];
    if (!arrow || !photo) return;
    e.preventDefault();
    const step = cropSide(photo, crop.zoom) / 20;
    setCrop(moveCrop(photo, crop, { x: crop.x + arrow[0] * step, y: crop.y + arrow[1] * step }));
  }

  return (
    <div
      className="picture-stage"
      dir="ltr"
      role="group"
      tabIndex={0}
      aria-label={t("Move the photo with the arrow keys")}
      onPointerDown={down}
      onPointerMove={move}
      onPointerUp={stop}
      onPointerCancel={stop}
      onKeyDown={key}
    >
      {children}
    </div>
  );
}
