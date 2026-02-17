import { Bath, Bed, IndianRupee, MapPin, Maximize, Star } from "lucide-react";

export default function PropertyCard({ item }) {
  const prop = item.property;

  return (
    <article className="property-card">
      <div className="property-card-header">
        <h4>{prop.title}</h4>
        <span className="score-badge">Score {item.score}</span>
      </div>

      <div className="property-meta">
        <MapPin
          size={12}
          style={{ display: "inline", verticalAlign: "-2px" }}
        />{" "}
        {prop.locality}, {prop.city} &middot; {prop.type}
      </div>

      <div className="property-specs">
        <span>
          <IndianRupee size={13} /> {(prop.price / 10000000).toFixed(2)} Cr
        </span>
        <span>
          <Bed size={13} /> {prop.bedrooms} BHK
        </span>
        <span>
          <Bath size={13} /> {prop.bathrooms} Bath
        </span>
        <span>
          <Maximize size={13} /> {prop.area_sqft} sqft
        </span>
        <span>
          <Star size={13} /> {prop.builder_rating}
        </span>
      </div>

      <div className="amenity-tags">
        {prop.amenities.map((a) => (
          <span key={a} className="amenity-tag">
            {a.replace(/_/g, " ")}
          </span>
        ))}
      </div>

      <ul className="reasons-list">
        {item.reasons.map((reason, idx) => (
          <li key={idx}>{reason}</li>
        ))}
      </ul>
    </article>
  );
}
