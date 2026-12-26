import { useAuth } from "../auth/AuthContext";
import IntroPopup from "./IntroPopup";

const seenKey = (user) => `bookbazz.intro.${user.id}`;

function seen(user) {
  try {
    return Boolean(localStorage.getItem(seenKey(user)));
  } catch {
    return false; // private mode
  }
}

/**
 * The film about the site, right after a reader's first login in this browser (also a sign-up or Try the demo).
 * Remembered here and not on the server, because all visitors share the demo account. Not over the question about gender.
 */
export default function IntroAfterLogin() {
  const { user, justLoggedIn, welcomed } = useAuth();
  if (!justLoggedIn || !user?.gender || seen(user)) return null;

  function close() {
    try {
      localStorage.setItem(seenKey(user), "1");
    } catch {
      /* private mode: it opens again after the next login */
    }
    welcomed();
  }
  return <IntroPopup onClose={close} />;
}
