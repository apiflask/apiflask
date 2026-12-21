import openapi_spec_validator as osv
import pytest

from apiflask import Schema
from apiflask.fields import Boolean, Float, Integer, List, Nested, String

from .schemas import Foo, ResponseHeader


def test_spec_with_dict_headers(app, client):
    @app.route('/foo')
    @app.output(
        Foo,
        headers={
            'X-boolean': Boolean(metadata={'description': 'A boolean header'}),
            'X-integer': Integer(metadata={'description': 'An integer header'}),
            'X-float': Float(metadata={'description': 'A float header'}),
            'X-string': String(metadata={'description': 'A string header'}),
            'X-array': List(String(), metadata={'description': 'An array header'}),
        },
    )
    def foo():
        pass

    rv = client.get('/openapi.json')
    assert rv.json['paths']['/foo']['get']['responses']['200']['headers'] == {
        'X-boolean': {
            'description': 'A boolean header',
            'required': False,
            'schema': {'type': 'boolean'},
        },
        'X-integer': {
            'description': 'An integer header',
            'required': False,
            'schema': {'type': 'integer'},
        },
        'X-float': {
            'description': 'A float header',
            'required': False,
            'schema': {'type': 'number'},
        },
        'X-string': {
            'description': 'A string header',
            'required': False,
            'schema': {'type': 'string'},
        },
        'X-array': {
            'description': 'An array header',
            'required': False,
            'schema': {'items': {'type': 'string'}, 'type': 'array'},
            'style': 'form',
            'explode': True,
        },
    }


def test_spec_with_empty_headers(app, client):
    @app.route('/foo')
    @app.output(Foo, headers={})
    def foo():
        pass

    rv = client.get('/openapi.json')
    assert rv.json['paths']['/foo']['get']['responses']['200']['headers'] == {}


def test_spec_with_schema_headers(app, client):
    @app.route('/foo')
    @app.output(Foo, headers=ResponseHeader)
    def foo():
        pass

    rv = client.get('/openapi.json')
    assert rv.json['paths']['/foo']['get']['responses']['200']['headers'] == {
        'X-Token': {
            'description': 'A custom token header',
            'required': True,
            'schema': {'type': 'string'},
        },
    }


@pytest.mark.parametrize('openapi_version', ['3.0.0', '3.1.0'])
def test_spec_validity_with_headers(app, client, openapi_version):
    app.config['OPENAPI_VERSION'] = openapi_version

    @app.route('/foo')
    @app.output(Foo, headers=ResponseHeader)
    def foo():
        pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)


@pytest.mark.parametrize('openapi_version', ['3.0.0', '3.1.0'])
def test_nullable_header_field_with_openapi_version(app, client, openapi_version):
    app.config['OPENAPI_VERSION'] = openapi_version

    class NullableHeaderField(Schema):
        x_nullable_header = String(data_key='X-Nullable-Header', allow_none=True)

    @app.get('/foo')
    @app.output(Foo, headers=NullableHeaderField)
    def foo():
        pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    expected = (
        {'nullable': True, 'type': 'string'}
        if openapi_version == '3.0.0'
        else {'type': ['string', 'null']}
    )
    assert (
        rv.json['paths']['/foo']['get']['responses']['200']['headers']['X-Nullable-Header'][
            'schema'
        ]
        == expected
    )


def test_nested_schema_in_output_headers(app, client):
    class OutHeaderChild(Schema):
        name = String()

    class OutHeaders(Schema):
        x_trace = Nested(OutHeaderChild)

    @app.get('/output-headers')
    @app.output(Foo, headers=OutHeaders)
    def output_headers():
        return {}

    @app.get('/output-headers-dict')
    @app.output(Foo, headers={'x_trace': Nested(OutHeaderChild)})
    def output_headers_dict():
        return {}

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)

    assert 'OutHeaderChild' in rv.json['components']['schemas']
    for path in ('/output-headers', '/output-headers-dict'):
        assert rv.json['paths'][path]['get']['responses']['200']['headers']['x-trace'][
            'schema'
        ] == {'$ref': '#/components/schemas/OutHeaderChild'}
