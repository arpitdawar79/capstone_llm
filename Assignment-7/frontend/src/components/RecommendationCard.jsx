export default function RecommendationCard({ item }) {
  const prop = item.property;

  return (
    <article className="card">
      <h3>{prop.title}</h3>
      <p className="muted">{prop.locality}, {prop.city} | {prop.type}</p>
      <p>
        <strong>Price:</strong> INR {prop.price.toLocaleString()} | <strong>Score:</strong> {item.score}
      </p>
      <p>
        <strong>Specs:</strong> {prop.bedrooms} BHK, {prop.bathrooms} Bath, {prop.area_sqft} sqft
      </p>
      <p><strong>Amenities:</strong> {prop.amenities.join(", ")}</p>
      <details>
        <summary>Why recommended</summary>
        <ul>
          {item.reasons.map((reason, idx) => (
            <li key={idx}>{reason}</li>
          ))}
        </ul>
      </details>
    </article>
  );
}
