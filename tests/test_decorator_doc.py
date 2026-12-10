import openapi_spec_validator as osv
import pytest
from flask.views import MethodView
from packaging.version import Version

from apiflask import Schema
from apiflask.fields import Nested, String

from .conftest import APISPEC_VERSION
from .schemas import CustomHTTPError, Foo


def test_doc_summary_and_description(app, client):
    @app.route('/foo')
    @app.doc(summary='summary from doc decorator')
    def foo():
        pass

    @app.route('/bar')
    @app.doc(summary='summary for bar', description='some description for bar')
    def bar():
        pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert rv.json['paths']['/foo']['get']['summary'] == 'summary from doc decorator'
    assert 'description' not in rv.json['paths']['/foo']['get']
    assert rv.json['paths']['/bar']['get']['summary'] == 'summary for bar'
    assert rv.json['paths']['/bar']['get']['description'] == 'some description for bar'


def test_doc_summary_and_description_with_methodview(app, client):
    @app.route('/baz')
    class Baz(MethodView):
        @app.doc(summary='summary from doc decorator')
        def get(self):
            pass

        @app.doc(summary='summary for baz', description='some description for baz')
        def post(self):
            pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert rv.json['paths']['/baz']['get']['summary'] == 'summary from doc decorator'
    assert 'description' not in rv.json['paths']['/baz']['get']
    assert rv.json['paths']['/baz']['post']['summary'] == 'summary for baz'
    assert rv.json['paths']['/baz']['post']['description'] == 'some description for baz'


def test_doc_tags(app, client):
    app.tags = ['foo', 'bar']

    @app.route('/foo')
    @app.doc(tags=['foo'])
    def foo():
        pass

    @app.route('/bar')
    @app.doc(tags=['foo', 'bar'])
    def bar():
        pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert rv.json['paths']['/foo']['get']['tags'] == ['foo']
    assert rv.json['paths']['/bar']['get']['tags'] == ['foo', 'bar']


def test_doc_tags_with_methodview(app, client):
    @app.route('/baz')
    class Baz(MethodView):
        @app.doc(tags=['foo'])
        def get(self):
            pass

        @app.doc(tags=['foo', 'bar'])
        def post(self):
            pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert rv.json['paths']['/baz']['get']['tags'] == ['foo']
    assert rv.json['paths']['/baz']['post']['tags'] == ['foo', 'bar']


def test_doc_hide(app, client):
    @app.route('/foo')
    @app.doc(hide=True)
    def foo():
        pass

    @app.get('/baz')
    def get_baz():
        pass

    @app.post('/baz')
    @app.doc(hide=True)
    def post_baz():
        pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert '/foo' not in rv.json['paths']
    assert '/baz' in rv.json['paths']
    assert 'get' in rv.json['paths']['/baz']
    assert 'post' not in rv.json['paths']['/baz']


def test_doc_hide_with_methodview(app, client):
    @app.route('/bar')
    class Bar(MethodView):
        def get(self):
            pass

        @app.doc(hide=True)
        def post(self):
            pass

    @app.route('/secret')
    class Secret(MethodView):
        @app.doc(hide=True)
        def get(self):
            pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert '/bar' in rv.json['paths']
    assert 'get' in rv.json['paths']['/bar']
    assert 'post' not in rv.json['paths']['/bar']
    assert '/secret' in rv.json['paths']


def test_doc_deprecated(app, client):
    @app.route('/foo')
    @app.doc(deprecated=True)
    def foo():
        pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert rv.json['paths']['/foo']['get']['deprecated']


def test_doc_deprecated_with_methodview(app, client):
    @app.route('/foo')
    class FooAPI(MethodView):
        @app.doc(deprecated=True)
        def get(self):
            pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert rv.json['paths']['/foo']['get']['deprecated']


def test_doc_responses(app, client):
    @app.route('/foo')
    @app.input(Foo)
    @app.output(Foo)
    @app.doc(responses={200: 'success', 400: 'bad', 404: 'not found', 500: 'server error'})
    def foo():
        pass

    @app.route('/bar')
    @app.input(Foo)
    @app.output(Foo)
    @app.doc(responses=[200, 400, 404, 500])
    def bar():
        pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert '200' in rv.json['paths']['/foo']['get']['responses']
    assert '400' in rv.json['paths']['/foo']['get']['responses']
    # overwrite existing error descriptions
    assert rv.json['paths']['/foo']['get']['responses']['200']['description'] == 'success'
    assert rv.json['paths']['/foo']['get']['responses']['400']['description'] == 'bad'
    assert '404' in rv.json['paths']['/foo']['get']['responses']
    assert rv.json['paths']['/foo']['get']['responses']['404']['description'] == 'not found'
    assert '500' in rv.json['paths']['/foo']['get']['responses']
    assert rv.json['paths']['/foo']['get']['responses']['500']['description'] == 'server error'

    assert '200' in rv.json['paths']['/bar']['get']['responses']
    assert '400' in rv.json['paths']['/bar']['get']['responses']
    assert (
        rv.json['paths']['/bar']['get']['responses']['200']['description'] == 'Successful response'
    )
    assert rv.json['paths']['/bar']['get']['responses']['400']['description'] == 'Bad Request'
    assert '404' in rv.json['paths']['/foo']['get']['responses']
    assert rv.json['paths']['/bar']['get']['responses']['404']['description'] == 'Not Found'
    assert '500' in rv.json['paths']['/bar']['get']['responses']
    assert (
        rv.json['paths']['/bar']['get']['responses']['500']['description']
        == 'Internal Server Error'
    )


def test_doc_responses_custom_spec(app, client):
    response_spec = {
        'description': 'Success',
        'content': {
            'application/json': {
                'schema': {
                    'type': 'object',
                    'properties': {
                        'data': {
                            'type': 'object',
                            'properties': {
                                'id': {'type': 'integer'},
                                'name': {'type': 'string'},
                            },
                        }
                    },
                }
            }
        },
    }

    @app.get('/foo')
    @app.input(Foo)
    @app.output(Foo)
    @app.doc(responses={200: response_spec})
    def foo():
        return {'message': 'Hello!'}

    @app.get('/bar')
    @app.doc(
        responses={
            200: {'description': 'Success', 'content': {'application/json': {'schema': Foo}}},
            400: {
                'description': 'Error',
                'content': {'application/json': {'schema': CustomHTTPError}},
            },
            404: {
                'description': 'Error',
                'content': {'application/json': {'schema': CustomHTTPError()}},
            },
        }
    )
    def say_hello():
        return {'message': 'Hello!'}

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert '200' in rv.json['paths']['/foo']['get']['responses']
    assert rv.json['paths']['/foo']['get']['responses']['200'] == response_spec

    assert '200' in rv.json['paths']['/bar']['get']['responses']
    assert '400' in rv.json['paths']['/bar']['get']['responses']
    assert '404' in rv.json['paths']['/bar']['get']['responses']
    assert rv.json['paths']['/bar']['get']['responses']['200']['description'] == 'Success'
    assert rv.json['paths']['/bar']['get']['responses']['400']['description'] == 'Error'
    assert rv.json['paths']['/bar']['get']['responses']['400']['content']['application/json'][
        'schema'
    ] == {'$ref': '#/components/schemas/CustomHTTPError'}

    # Check schema fields individually to avoid ordering issues
    schema = rv.json['components']['schemas']['CustomHTTPError']
    assert schema['type'] == 'object'
    assert schema['properties'] == {
        'status_code': {'type': 'string'},
        'message': {'type': 'string'},
        'custom': {'type': 'string'},
    }
    assert set(schema['required']) == {'custom', 'message', 'status_code'}
    # In apispec >= 6.8.3, additionalProperties should be False (or omitted, treated as False)
    if APISPEC_VERSION >= Version('6.8.3'):
        assert schema.get('additionalProperties', False) is False
    else:
        assert 'additionalProperties' not in schema


def test_doc_responses_additional_content_type(app, client):
    """Verify that it is possible to add additional media types for a response's status code."""
    description = 'something'

    @app.route('/foo')
    @app.input(Foo)
    @app.output(Foo)
    @app.doc(
        responses={
            200: {
                'content': {
                    'text/html': {},
                },
            },
        }
    )
    def foo():
        pass

    @app.route('/bar')
    @app.input(Foo)
    @app.output(Foo)
    @app.doc(
        responses={
            200: {
                'content': {
                    'text/html': {},
                },
                'description': description,
            },
        }
    )
    def bar():
        pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert '200' in rv.json['paths']['/foo']['get']['responses']
    assert 'application/json' in rv.json['paths']['/foo']['get']['responses']['200']['content']
    assert 'text/html' in rv.json['paths']['/foo']['get']['responses']['200']['content']
    assert (
        rv.json['paths']['/foo']['get']['responses']['200']['description'] == 'Successful response'
    )
    assert '200' in rv.json['paths']['/bar']['get']['responses']
    assert 'application/json' in rv.json['paths']['/bar']['get']['responses']['200']['content']
    assert 'text/html' in rv.json['paths']['/bar']['get']['responses']['200']['content']
    assert rv.json['paths']['/bar']['get']['responses']['200']['description'] == description


def test_doc_responses_with_methodview(app, client):
    @app.route('/foo')
    class FooAPI(MethodView):
        @app.input(Foo)
        @app.output(Foo)
        @app.doc(responses={200: 'success', 400: 'bad', 404: 'not found', 500: 'server error'})
        def get(self):
            pass

    @app.route('/bar')
    class BarAPI(MethodView):
        @app.input(Foo)
        @app.output(Foo)
        @app.doc(responses=[200, 400, 404, 500])
        def get(self):
            pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert '200' in rv.json['paths']['/foo']['get']['responses']
    assert '400' in rv.json['paths']['/foo']['get']['responses']
    # don't overwrite exist error description
    assert rv.json['paths']['/foo']['get']['responses']['200']['description'] == 'success'
    assert rv.json['paths']['/foo']['get']['responses']['400']['description'] == 'bad'
    assert '404' in rv.json['paths']['/foo']['get']['responses']
    assert rv.json['paths']['/foo']['get']['responses']['404']['description'] == 'not found'
    assert '500' in rv.json['paths']['/foo']['get']['responses']
    assert rv.json['paths']['/foo']['get']['responses']['500']['description'] == 'server error'

    assert '200' in rv.json['paths']['/bar']['get']['responses']
    assert '400' in rv.json['paths']['/bar']['get']['responses']
    assert (
        rv.json['paths']['/bar']['get']['responses']['200']['description'] == 'Successful response'
    )
    assert rv.json['paths']['/bar']['get']['responses']['400']['description'] == 'Bad Request'
    assert '404' in rv.json['paths']['/foo']['get']['responses']
    assert rv.json['paths']['/bar']['get']['responses']['404']['description'] == 'Not Found'
    assert '500' in rv.json['paths']['/bar']['get']['responses']
    assert (
        rv.json['paths']['/bar']['get']['responses']['500']['description']
        == 'Internal Server Error'
    )


def test_doc_operationid(app, client):
    @app.route('/foo')
    @app.doc(operation_id='getSomeFoo')
    def foo():
        pass

    @app.route('/bar')
    def bar():
        pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert rv.json['paths']['/foo']['get']['operationId'] == 'getSomeFoo'
    assert 'operationId' not in rv.json['paths']['/bar']['get']


def test_doc_security(app, client):
    @app.route('/foo')
    @app.doc(security='ApiKeyAuth')
    def foo():
        pass

    @app.route('/bar')
    @app.doc(security=['BasicAuth', 'ApiKeyAuth'])
    def bar():
        pass

    @app.route('/baz')
    @app.doc(security=[{'OAuth2': ['read', 'write']}])
    def baz():
        pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert rv.json['paths']['/foo']['get']['security'] == [{'ApiKeyAuth': []}]
    assert rv.json['paths']['/bar']['get']['security'] == [{'BasicAuth': []}, {'ApiKeyAuth': []}]
    assert rv.json['paths']['/baz']['get']['security'] == [{'OAuth2': ['read', 'write']}]


def test_doc_security_invalid_value(app):
    @app.route('/foo')
    @app.doc(security={'BasicAuth': []})
    def foo():
        pass

    with pytest.raises(ValueError):
        app.spec


def test_doc_responses_headers(app, client):
    """Verify that a custom response spec can declare headers."""

    class HeaderSchema(Schema):
        x_token = String(metadata={'description': 'The token.'})

    @app.route('/schema')
    @app.doc(
        responses={
            404: {
                'description': 'Error',
                'content': {'application/json': {'schema': CustomHTTPError}},
                'headers': HeaderSchema,
            },
        }
    )
    def with_schema():
        pass

    @app.route('/instance')
    @app.doc(responses={404: {'description': 'Error', 'headers': HeaderSchema()}})
    def with_instance():
        pass

    @app.route('/fields')
    @app.doc(
        responses={
            404: {
                'description': 'Error',
                'headers': {'x_token': String(metadata={'description': 'The token.'})},
            },
        }
    )
    def with_fields_dict():
        pass

    @app.route('/raw')
    @app.doc(
        responses={
            404: {
                'description': 'Error',
                'headers': {'X-Token': {'schema': {'type': 'string'}}},
            },
        }
    )
    def with_raw_dict():
        pass

    @app.route('/none')
    @app.doc(responses={404: {'description': 'Error'}})
    def without_headers():
        pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)

    responses = {
        path: rv.json['paths'][f'/{path}']['get']['responses']['404']
        for path in ('schema', 'instance', 'fields', 'raw', 'none')
    }

    # A schema class or instance is converted the same way `@app.output(headers=...)`
    # does, including the header name normalization
    expected = {
        'x-token': {
            'description': 'The token.',
            'required': False,
            'schema': {'type': 'string'},
        }
    }
    assert responses['schema']['headers'] == expected
    assert responses['instance']['headers'] == expected

    # A dict of marshmallow fields is the other shape `@app.output(headers=...)`
    # takes, so it is converted too instead of landing in the spec verbatim
    assert responses['fields']['headers'] == expected

    # The rest of the response spec is still applied
    assert responses['schema']['content']['application/json']['schema'] == {
        '$ref': '#/components/schemas/CustomHTTPError'
    }

    # A dict of anything else is already an OpenAPI headers object and is passed through
    assert responses['raw']['headers'] == {'X-Token': {'schema': {'type': 'string'}}}

    # No headers key means no headers in the spec
    assert 'headers' not in responses['none']


def test_doc_responses_nested_headers_schema(app, client):
    class DocHeaderChild(Schema):
        name = String()

    class DocHeaders(Schema):
        x_doc = Nested(DocHeaderChild)

    @app.get('/doc-headers')
    @app.doc(responses={202: {'description': 'Accepted', 'headers': DocHeaders}})
    @app.output(Foo)
    def doc_headers():
        return {}

    @app.get('/doc-headers-dict')
    @app.doc(
        responses={202: {'description': 'Accepted', 'headers': {'x_doc': Nested(DocHeaderChild)}}}
    )
    @app.output(Foo)
    def doc_headers_dict():
        return {}

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)

    assert 'DocHeaderChild' in rv.json['components']['schemas']
    for path in ('/doc-headers', '/doc-headers-dict'):
        assert rv.json['paths'][path]['get']['responses']['202']['headers']['x-doc']['schema'] == {
            '$ref': '#/components/schemas/DocHeaderChild'
        }
