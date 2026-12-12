import tempfile
from pathlib import Path


def before_scenario(context, scenario):
    context.directory = tempfile.TemporaryDirectory()
    context.repo = Path(context.directory.name)


def after_scenario(context, scenario):
    context.directory.cleanup()
