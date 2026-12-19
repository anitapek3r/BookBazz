import Icon from "./Icon";
import { useEffect, useState } from "react";
import api, { errorMessage } from "../api/client";
import CityPicker from "./CityPicker";
import Modal from "./Modal";
import { translate as t } from "../i18n";

const MAX_CITIES = 5;

/** My pickup cities (up to 5): where buyers can collect books. Shown on my listings; used by the Market's "near" filter. */
export default function PickupCities() {
  const [cities, setCities] = useState(null);
  const [adding, setAdding] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/profile/cities/").then((res) => setCities(res.data));
  }, []);

  async function add(city) {
    setBusy(true);
    setError("");
    try {
      const res = await api.post("/profile/cities/", city);
      setCities((c) => [...c, res.data]);
      setAdding(false);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove(city) {
    setError("");
    try {
      await api.delete(`/profile/cities/${city.id}/`);
      setCities((c) => c.filter((x) => x.id !== city.id));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  if (!cities) return null;
  return (
    <section className="pickup-cities" aria-labelledby="pickup-title">
      <h2 id="pickup-title" className="pickup-title">
        {t("Pickup cities")}
      </h2>
      <ul className="city-chips">
        {cities.map((city) => (
          <li key={city.id} className="city-chip" title={city.full_name}>
            <span dir="auto">{city.name}</span>
            <button type="button" onClick={() => remove(city)} aria-label={t("Remove {city}", { city: city.name })}>
              <Icon name="close" size={14} />
            </button>
          </li>
        ))}
        {cities.length < MAX_CITIES && (
          <li>
            <button type="button" className="btn btn-small" onClick={() => setAdding(true)}>
              + {t("Add city")}
            </button>
          </li>
        )}
      </ul>
      {cities.length === 0 && (
        <p className="muted pickup-hint">
          {t("Add where buyers can pick up your books, so they find you with “Near a city” in the Market.")}
        </p>
      )}
      {error && !adding && <p className="form-error">{error}</p>}

      <Modal open={adding} onClose={() => setAdding(false)} title={t("Add a pickup city")}>
        <p className="muted">You can add up to {MAX_CITIES} cities. Buyers see them on your books.</p>
        <CityPicker id="pickup-city" label={t("Pickup city")} onPick={add} busy={busy} />
        {error && <p className="form-error">{error}</p>}
      </Modal>
    </section>
  );
}
