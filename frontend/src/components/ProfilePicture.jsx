import { useState } from "react";
import { mediaUrl } from "../api/client";
import mascotFace from "../assets/profile-pic.png";
import "../styles/picture.css";

/** A reader's round picture, or the mascot's face when there is none (or it doesn't load). The name is always next to it. */
export default function ProfilePicture({ src }) {
  const [failed, setFailed] = useState(null); // the address that didn't load
  const own = src && src !== failed;
  return (
    <img
      src={own ? mediaUrl(src) : mascotFace}
      alt=""
      className={`profile-pic ${own ? "own" : ""}`}
      onError={own ? () => setFailed(src) : undefined}
    />
  );
}
