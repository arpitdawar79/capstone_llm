import { useState } from "react";
import { fetchRecommendations } from "./api";
import RecommendationCard from "./components/RecommendationCard";
import TracePanel from "./components/TracePanel";

const initialForm = {
  message: "Looking for a family apartment near metro with parking in Mumbai under 1.8 crore",
  budget: 18000000,
  min_bedrooms: 2,
  preferred_locality: "Andheri West",
  property_type: "apartment",
  must_haves: "parking, metro_nearby, security"
};

export default function App() {
  const [form, setForm] = useState(initialForm);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function onSubmit(event) {
    event.preventDefault();
    setLoading(true);
    setError("");

    try {
      const payload = {
        ...form,
        must_haves: form.must_haves
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean)
      };
      const data = await fetchRecommendations(payload);
      setResult(data);
    } catch (err) {
      setError(err.message || "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="container">
      <header>
        <h1>HomeMatch AI - Real Estate Agent Orchestrator</h1>
        <p>
          Multi-agent pipeline: Intake Agent -> Matching Agent -> Advisory Agent
        </p>
      </header>

      <section className="panel">
        <h2>Buyer Requirements</h2>
        <form onSubmit={onSubmit} className="form-grid">
          <label>
            Buyer message
            <textarea
              value={form.message}
              onChange={(e) => setForm({ ...form, message: e.target.value })}
              rows={4}
              required
            />
          </label>

          <label>
            Budget (INR)
            <input
              type="number"
              value={form.budget}
              onChange={(e) => setForm({ ...form, budget: Number(e.target.value) })}
              min={1000000}
              required
            />
          </label>

          <label>
            Minimum bedrooms
            <input
              type="number"
              value={form.min_bedrooms}
              onChange={(e) => setForm({ ...form, min_bedrooms: Number(e.target.value) })}
              min={1}
              max={6}
              required
            />
          </label>

          <label>
            Preferred locality
            <input
              type="text"
              value={form.preferred_locality}
              onChange={(e) => setForm({ ...form, preferred_locality: e.target.value })}
            />
          </label>

          <label>
            Property type
            <select
              value={form.property_type}
              onChange={(e) => setForm({ ...form, property_type: e.target.value })}
            >
              <option value="apartment">Apartment</option>
              <option value="villa">Villa</option>
              <option value="studio">Studio</option>
            </select>
          </label>

          <label>
            Must-haves (comma separated)
            <input
              type="text"
              value={form.must_haves}
              onChange={(e) => setForm({ ...form, must_haves: e.target.value })}
            />
          </label>

          <button type="submit" disabled={loading}>
            {loading ? "Running agents..." : "Get Recommendations"}
          </button>
        </form>
      </section>

      {error && <p className="error">{error}</p>}

      {result && (
        <>
          <section className="panel">
            <h2>Advisor Summary</h2>
            <p>{result.summary}</p>
          </section>

          <section className="panel">
            <h2>Top Properties</h2>
            <div className="cards">
              {result.recommendations.map((item) => (
                <RecommendationCard key={item.property.id} item={item} />
              ))}
            </div>
          </section>

          <TracePanel trace={result.trace} />
        </>
      )}
    </main>
  );
}
