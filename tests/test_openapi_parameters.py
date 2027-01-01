import openapi_spec_validator as osv
import pytest

from apiflask import Schema
from apiflask.fields import List, Nested, String

from .schemas import DelimitedListQuery, NullableFieldSchema


def test_query_delimited_list_support(app, client):
    @app.route('/users')
    @app.input(DelimitedListQuery, location='query')
    def get_users(query_data):
        """Get Users"""
        return query_data['tags']

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert rv.json['paths']['/users']['get']['parameters'][0]['name'] == 'tags'
    assert rv.json['paths']['/users']['get']['parameters'][0]['style'] == 'form'
    assert rv.json['paths']['/users']['get']['parameters'][0]['explode'] is False

    rv = client.get('/users?tags=admin,editor,user')
    assert rv.status_code == 200
    assert rv.json == ['admin', 'editor', 'user']


@pytest.mark.parametrize('openapi_version', ['3.0.0', '3.1.0'])
@pytest.mark.parametrize(
    'location, expected_in',
    [('query', 'query'), ('headers', 'header'), ('cookies', 'cookie')],
)
def test_nullable_input_field_with_openapi_version(
    app, client, openapi_version, location, expected_in
):
    app.config['OPENAPI_VERSION'] = openapi_version

    @app.get('/foo')
    @app.input(NullableFieldSchema, location=location)
    def foo(**kwargs):
        return {}

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)

    assert len(rv.json['paths']['/foo']['get']['parameters']) == 1
    parameters = rv.json['paths']['/foo']['get']['parameters'][0]
    assert parameters['name'] == 'name'
    assert parameters['in'] == expected_in
    expected = (
        {'nullable': True, 'type': 'string'}
        if openapi_version == '3.0.0'
        else {'type': ['string', 'null']}
    )
    assert parameters['schema'] == expected


def test_spec_valid_after_openapi_version_update(app):
    @app.get('/foo')
    @app.input(NullableFieldSchema, location='query')
    def foo(**kwargs):
        return {}

    app.config['OPENAPI_VERSION'] = '3.1.0'
    spec = app.spec
    osv.validate(spec)
    assert spec['openapi'] == '3.1.0'
    assert spec['paths']['/foo']['get']['parameters'][0]['schema'] == {'type': ['string', 'null']}

    app.config['OPENAPI_VERSION'] = '3.0.0'
    spec = app.spec
    osv.validate(spec)
    assert spec['openapi'] == '3.0.0'
    assert spec['paths']['/foo']['get']['parameters'][0]['schema'] == {
        'nullable': True,
        'type': 'string',
    }


@pytest.mark.parametrize(
    'location',
    ['query', 'querystring', 'headers', 'cookies'],
)
def test_nested_schema_in_non_body_input_parameters(app, client, location):
    class GrandChild(Schema):
        code = String()

    class Child(Schema):
        name = String()
        grand_child = Nested(GrandChild)

    class Parent(Schema):
        nested = Nested(Child)

    @app.get('/foo')
    @app.input(Parent, location=location)
    def foo(**kwargs):
        return {}

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)

    schemas = rv.json['components']['schemas']
    assert 'Child' in schemas
    assert 'GrandChild' in schemas
    params = rv.json['paths']['/foo']['get']['parameters']
    assert params[0]['schema'] == {'$ref': '#/components/schemas/Child'}


def test_list_nested_schema_in_query_parameters(app, client):
    class ItemChild(Schema):
        name = String()

    class QueryParent(Schema):
        items = List(Nested(ItemChild))

    @app.get('/items')
    @app.input(QueryParent, location='query')
    def get_items(query_data):
        return {}

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)

    assert 'ItemChild' in rv.json['components']['schemas']
    assert rv.json['paths']['/items']['get']['parameters'][0]['schema'] == {
        'type': 'array',
        'items': {'$ref': '#/components/schemas/ItemChild'},
    }


@pytest.mark.parametrize('location', ['view_args', 'path'])
def test_nested_schema_in_path_input_parameters(app, client, location):
    class PathChild(Schema):
        name = String()

    class PathArgs(Schema):
        pet_id = Nested(PathChild)

    @app.get('/pets/<pet_id>')
    @app.input(PathArgs, location=location)
    def get_pet(pet_id, **kwargs):
        return {}

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)

    assert 'PathChild' in rv.json['components']['schemas']
    assert rv.json['paths']['/pets/{pet_id}']['get']['parameters'][0]['schema'] == {
        '$ref': '#/components/schemas/PathChild'
    }


def test_nested_schema_in_parameters_respects_schema_name_resolver(app, client):
    class QueryChildSchema(Schema):
        name = String()

    class QuerySchema(Schema):
        filter = Nested(QueryChildSchema)

    @app.get('/query')
    @app.input(QuerySchema, location='query')
    def query(query_data):
        return {}

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)

    assert 'QueryChildSchema' in rv.json['components']['schemas']
    assert rv.json['paths']['/query']['get']['parameters'][0]['schema'] == {
        '$ref': '#/components/schemas/QueryChildSchema'
    }
