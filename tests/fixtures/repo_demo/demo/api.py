"""The service that answers one request."""
from demo import schema
from demo.pipeline.runner import run_pipeline


class Service:
    def handle(self, request):
        schema.validate(request)
        return run_pipeline(request)
