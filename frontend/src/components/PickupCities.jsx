import { useEffect, useState } from "react";
import api, { errorMessage } from "../api/client";
import CityPicker from "./CityPicker";
import Modal from "./Modal";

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
        Pickup cities
      </h2>
      <ul className="city-chips">
        {cities.map((city) => (
          <li key={city.id} className="city-chip" title={city.full_name}>
            <span dir="auto">{city.name}</span>
            <button type="button" onClick={() => remove(city)} aria-label={`Remove ${city.name}`}>
              ✕
            </button>
          </li>
        ))}
        {cities.length < MAX_CITIES && (
          <li>
            <button type="button" className="btn btn-small" onClick={() => setAdding(true)}>
              + Add city
            </button>
          </li>
        )}
      </ul>
      {cities.length === 0 && (
        <p className="muted pickup-hint">
          Add where buyers can pick up your books, so they find you with “Near me” in the Market.
        </p>
      )}
      {error && !adding && <p className="form-error">{error}</p>}

      <Modal open={adding} onClose={() => setAdding(false)} title="Add a pickup city">
        <p className="muted">You can add up to {MAX_CITIES} cities. Buyers see them on your books.</p>
        <CityPicker id="pickup-city" label="Pickup city" onPick={add} busy={busy} />
        {error && <p className="form-error">{error}</p>}
      </Modal>
    </section>
  );
}
