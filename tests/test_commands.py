import json

import pytest
import yaml

from apiflask.commands import spec_command

from .schemas import Foo, Qux


def test_flask_spec_stdout(app, cli_runner):
    result = cli_runner.invoke(spec_command)
    assert 'openapi' in result.output
    assert json.loads(result.output) == app.spec


def test_flask_spec_output(app, cli_runner, tmp_path):
    local_spec_path = tmp_path / 'openapi.json'
    result = cli_runner.invoke(spec_command, ['--output', str(local_spec_path)])
    assert 'openapi' in result.output
    with open(local_spec_path) as f:
        assert json.loads(f.read()) == app.spec


def test_flask_spec_fields_order(app, cli_runner):
    @app.get('/foo')
    @app.output(Foo)
    def foo():
        pass

    result = cli_runner.invoke(spec_command)
    assert 'openapi' in result.output
    assert json.loads(result.output) == app.spec
    assert list(json.loads(result.output)['components']['schemas']['Foo']['properties'].keys()) == [
        'id',
        'name',
    ]


@pytest.mark.parametrize('format', ['json', 'yaml', 'yml', 'foo'])
def test_flask_spec_format(app, cli_runner, format, tmp_path):
    local_spec_path = tmp_path / 'openapi.json'

    @app.get('/')
    def hello():
        pass

    stdout_result = cli_runner.invoke(spec_command, ['--format', format])
    file_result = cli_runner.invoke(
        spec_command, ['--format', format, '--output', str(local_spec_path)]
    )
    if format == 'json':
        assert '"title": "APIFlask",' in stdout_result.output
        assert '"title": "APIFlask",' in file_result.output
    elif format.startswith('y'):
        assert 'title: APIFlask' in stdout_result.output
        assert 'title: APIFlask' in file_result.output
    else:
        assert 'Invalid value' in stdout_result.output
        assert 'Invalid value' in file_result.output


def test_flask_spec_format_yaml(app, cli_runner):
    app.config['SPEC_FORMAT'] = 'yaml'

    result = cli_runner.invoke(spec_command, ['--format', 'json'])
    spec = json.loads(result.output)
    assert isinstance(spec, dict)
    assert 'openapi' in spec

    result = cli_runner.invoke(spec_command, ['--format', 'yaml'])
    # JSON is also valid YAML, so safe_load alone cannot verify the
    # output format; json.loads checks the YAML formatting.
    with pytest.raises(json.JSONDecodeError):
        json.loads(result.output)
    spec = yaml.safe_load(result.output)
    assert isinstance(spec, dict)
    assert 'openapi' in spec


def test_flask_spec_format_json(app, cli_runner):
    app.config['SPEC_FORMAT'] = 'json'

    result = cli_runner.invoke(spec_command, ['--format', 'yaml'])
    # JSON is also valid YAML, so safe_load alone cannot verify the
    # output format; json.loads checks the YAML formatting.
    with pytest.raises(json.JSONDecodeError):
        json.loads(result.output)
    spec = yaml.safe_load(result.output)
    assert isinstance(spec, dict)
    assert 'openapi' in spec

    result = cli_runner.invoke(spec_command, ['--format', 'json'])
    spec = json.loads(result.output)
    assert isinstance(spec, dict)
    assert 'openapi' in spec


@pytest.mark.parametrize('indent', [0, 2, 4])
def test_flask_spec_indent(cli_runner, indent, tmp_path):
    local_spec_path = tmp_path / 'openapi.json'
    stdout_result = cli_runner.invoke(spec_command, ['--indent', indent])
    file_result = cli_runner.invoke(
        spec_command, ['--indent', indent, '--output', str(local_spec_path)]
    )
    if indent == 0:
        assert '{"info": {' in stdout_result.output
        assert '{"info": {' in file_result.output
    else:
        assert f'{{\n{" " * indent}"info": {{' in stdout_result.output
        assert f'{{\n{" " * indent}"info": {{' in file_result.output


def test_flask_spec_quiet(app, cli_runner):
    result = cli_runner.invoke(spec_command, ['--quiet'])
    assert result.output == ''


def test_flask_spec_decimal_field(app, cli_runner):
    @app.get('/qux')
    @app.output(Qux)
    def qux():
        pass

    result = cli_runner.invoke(spec_command)
    assert 'openapi' in result.output
