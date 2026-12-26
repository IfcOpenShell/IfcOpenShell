"""Generator entry point: express_parser.py schema.exp schema_json."""

from schema_class import LateBoundJsonWriter, SchemaClass


class Generator(SchemaClass):
    def __init__(self, mapping):
        super().__init__(mapping, code=LateBoundJsonWriter)
