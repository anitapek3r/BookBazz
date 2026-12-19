import { Link } from "react-router-dom";
import { getLanguage, getLocale, translate as t } from "../i18n";
import { CONTACT_EMAIL, privacy, TERMS_VERSION, terms } from "../legal";
import "../styles/legal.css";

/** "See [account settings](/account)." -> text with a link. */
function Text({ children }) {
  return children.split(/(\[[^\]]+\]\([^)]+\))/).map((part, i) => {
    const link = part.match(/^\[(.+)\]\((.+)\)$/);
    if (!link) return part;
    return (
      <Link key={i} to={link[2]} onClick={() => window.scrollTo({ top: 0 })}>
        {link[1]}
      </Link>
    );
  });
}

function Document({ texts }) {
  const { title, intro, sections } = texts[getLanguage()];
  const date = new Date(`${TERMS_VERSION}T12:00`).toLocaleDateString(getLocale(), { dateStyle: "long" });
  return (
    <article className="page legal">
      <h1>{title}</h1>
      <p className="muted">{t("Last updated: {date}", { date })}</p>
      {intro.map((text) => (
        <p key={text}>
          <Text>{text}</Text>
        </p>
      ))}
      {sections.map((section) => (
        <section key={section.title}>
          <h2>{section.title}</h2>
          {section.text?.map((text) => (
            <p key={text}>
              <Text>{text}</Text>
            </p>
          ))}
          {section.list && (
            <ul>
              {section.list.map((item) =>
                Array.isArray(item) ? (
                  <li key={item[0]}>
                    <strong>{item[0]}:</strong> {item[1]}
                  </li>
                ) : (
                  <li key={item}>{item}</li>
                ),
              )}
            </ul>
          )}
        </section>
      ))}
    </article>
  );
}

export const Privacy = () => <Document texts={privacy} />;
export const Terms = () => <Document texts={terms} />;

export function Contact() {
  return (
    <article className="page legal">
      <h1>{t("Contact")}</h1>
      <section>
        <h2>{t("Write to us")}</h2>
        {CONTACT_EMAIL ? (
          <p>
            <a href={`mailto:${CONTACT_EMAIL}`} dir="ltr">
              {CONTACT_EMAIL}
            </a>
          </p>
        ) : (
          <p>{t("The contact email will be added here before the site opens to everyone.")}</p>
        )}
      </section>
      <section>
        <h2>{t("A problem with a book, a message or a user")}</h2>
        <p>{t("Use “Report” next to it. That way we see exactly what you mean. The other side isn't told.")}</p>
      </section>
      <section>
        <h2>{t("Your account and your information")}</h2>
        <p>
          {t("You can change your email and password, download your information or delete your account yourself.")}{" "}
          <Link to="/account">{t("Account settings")}</Link>
        </p>
        <p>
          {t("Can't log in?")} <Link to="/forgot-password">{t("Choose a new password")}</Link>
        </p>
      </section>
    </article>
  );
}
