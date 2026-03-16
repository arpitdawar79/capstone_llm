"""
ChromaDB vector store for semantic property search.
"""

from __future__ import annotations

import chromadb
from chromadb.config import Settings
from openai import OpenAI

from models import Property


class PropertyVectorStore:
    """Manages ChromaDB collection for property embeddings."""

    def __init__(self, openai_client: OpenAI, collection_name: str = "properties"):
        self.client = chromadb.Client(Settings(anonymized_telemetry=False))
        self.openai = openai_client
        self.collection_name = collection_name
        self.collection = None

    def initialize(self, properties: list[Property]) -> None:
        """Initialize or recreate the collection with property embeddings."""
        # Delete existing collection if it exists
        try:
            self.client.delete_collection(name=self.collection_name)
        except Exception:
            pass

        # Create new collection
        self.collection = self.client.create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"}
        )

        # Generate embeddings and add to collection
        if not properties:
            return

        documents = []
        metadatas = []
        ids = []

        for prop in properties:
            # Create rich text description for embedding
            doc = self._create_property_document(prop)
            documents.append(doc)
            
            # Store property data as metadata
            metadatas.append({
                "id": prop.id,
                "title": prop.title,
                "locality": prop.locality,
                "city": prop.city,
                "type": prop.type,
                "price": prop.price,
                "bedrooms": prop.bedrooms,
                "bathrooms": prop.bathrooms,
                "area_sqft": prop.area_sqft,
                "amenities": ",".join(prop.amenities),
                "distance_to_metro_km": prop.distance_to_metro_km,
                "builder_rating": prop.builder_rating,
            })
            ids.append(prop.id)

        # Generate embeddings using OpenAI
        embeddings = self._generate_embeddings(documents)

        # Add to ChromaDB
        self.collection.add(
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )

    def search(
        self,
        query: str,
        n_results: int = 10,
        filters: dict | None = None
    ) -> list[dict]:
        """
        Semantic search for properties matching the query.
        
        Args:
            query: Natural language search query
            n_results: Number of results to return
            filters: Optional metadata filters (e.g., {"city": "Mumbai"})
        
        Returns:
            List of property metadata dictionaries
        """
        if not self.collection:
            return []

        # Generate query embedding
        query_embedding = self._generate_embeddings([query])[0]

        # Search ChromaDB
        where = filters if filters else None
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where
        )

        # Convert to list of property dicts
        if not results["metadatas"] or not results["metadatas"][0]:
            return []

        properties = []
        for metadata in results["metadatas"][0]:
            prop_dict = dict(metadata)
            # Convert string amenities back to list
            prop_dict["amenities"] = prop_dict["amenities"].split(",") if prop_dict["amenities"] else []
            # Convert numeric fields
            prop_dict["price"] = int(prop_dict["price"])
            prop_dict["bedrooms"] = int(prop_dict["bedrooms"])
            prop_dict["bathrooms"] = int(prop_dict["bathrooms"])
            prop_dict["area_sqft"] = int(prop_dict["area_sqft"])
            prop_dict["distance_to_metro_km"] = float(prop_dict["distance_to_metro_km"])
            prop_dict["builder_rating"] = float(prop_dict["builder_rating"])
            properties.append(prop_dict)

        return properties

    def _create_property_document(self, prop: Property) -> str:
        """Create a rich text description of the property for embedding."""
        amenities_str = ", ".join(prop.amenities)
        return (
            f"{prop.title} is a {prop.type} property in {prop.locality}, {prop.city}. "
            f"It has {prop.bedrooms} bedrooms, {prop.bathrooms} bathrooms, and {prop.area_sqft} square feet. "
            f"Price: INR {prop.price:,}. "
            f"Amenities include: {amenities_str}. "
            f"Distance to metro: {prop.distance_to_metro_km} km. "
            f"Builder rating: {prop.builder_rating}/5.0."
        )

    def _generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings using OpenAI API."""
        response = self.openai.embeddings.create(
            model="text-embedding-3-small",
            input=texts
        )
        return [item.embedding for item in response.data]
