"""Vector service configuration."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Attributes:
        qdrant_url: Qdrant gRPC/HTTP endpoint.
        qdrant_api_key: Optional API key for Qdrant Cloud.
        clip_model_path: Path to the CLIP ViT-B/32 ONNX model file.
        text_collection: Qdrant collection name for text embeddings.
        image_collection: Qdrant collection name for image embeddings.
        phash_collection: Qdrant collection name for perceptual hash index.
        embedding_dim: CLIP embedding dimensionality (512 for ViT-B/32).
        cosine_sim_threshold: Minimum cosine similarity for near-duplicate detection.
    """

    qdrant_url: str = "http://qdrant:6333"
    qdrant_api_key: str = ""
    clip_model_path: str = "/models/clip_vit_b32.onnx"
    text_collection: str = "text_embeddings"
    image_collection: str = "image_embeddings"
    phash_collection: str = "phash_index"
    embedding_dim: int = 512
    cosine_sim_threshold: float = 0.90

    model_config = {"env_prefix": "VECTOR_"}


settings = Settings()
