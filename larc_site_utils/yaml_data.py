"""Make YAML files in the content directory available to templates.

Every ``.yaml``/``.yml`` file under ``PATH`` is parsed and exposed to Jinja as
``yaml_data[<basename>]``, so ``content/people.yaml`` is reachable in a template
as ``yaml_data.people``.

Settings
--------
None. Files are discovered by walking ``PATH``.
"""

import logging
import os

import yaml
from pelican import signals

logger = logging.getLogger(__name__)


def load_yaml_files(content_path):
    """Return ``{basename: parsed_yaml}`` for every YAML file under a directory.

    Files are visited in sorted order so that two files sharing a basename
    resolve the same way on every build rather than depending on the order the
    filesystem happens to hand back.
    """
    data = {}
    for root, dirs, files in os.walk(content_path):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(('.yaml', '.yml')):
                continue
            path = os.path.join(root, name)
            try:
                with open(path, encoding='utf-8') as f:
                    data[os.path.splitext(name)[0]] = yaml.safe_load(f)
            except (OSError, yaml.YAMLError) as e:
                # A malformed data file shouldn't take down the whole build:
                # the page that reads it renders empty and the error is logged.
                logger.error('yaml_data: could not load %s: %s', path, e)
    return data


def add_yaml_data(generator):
    content_path = generator.settings.get('PATH', 'content')
    generator.env.globals['yaml_data'] = load_yaml_files(content_path)


def register():
    signals.generator_init.connect(add_yaml_data)
