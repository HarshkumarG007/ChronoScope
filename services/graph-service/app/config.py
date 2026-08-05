"""Graph service configuration."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Settings for the graph service.

    Attributes:
        neo4j_uri: Bolt URI for the Neo4j instance.
        neo4j_user: Neo4j username.
        neo4j_password: Neo4j password.
        neo4j_database: Target database name.
    """

    neo4j_uri: str = "bolt://neo4j:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "changeme"
    neo4j_database: str = "chronoscope"

    model_config = {"env_prefix": "GRAPH_"}


settings = Settings()
