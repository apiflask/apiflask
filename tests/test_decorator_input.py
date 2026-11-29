import io
from functools import wraps

import openapi_spec_validator as osv
import pytest
from flask import request
from flask.views import MethodView
from marshmallow import post_load
from packaging.version import Version
from pydantic import BaseModel
from werkzeug.datastructures import FileStorage

from apiflask import APIBlueprint, Schema
from apiflask.fields import Integer, String
from apiflask.validators import Length, OneOf

from .conftest import APISPEC_VERSION
from .schemas import Bar, EnumPathParameter, Files, Foo, Form, FormAndFiles


def test_input(app, client):
    @app.route('/foo', methods=['POST'])
    @app.input(Foo)
    def foo(json_data):
        return json_data

    @app.route('/bar')
    class Bar(MethodView):
        @app.input(Foo)
        def post(self, json_data):
            return json_data

    for rule in ['/foo', '/bar']:
        rv = client.post(rule)
        assert rv.status_code == 422
        assert rv.json == {
            'detail': {'json': {'name': ['Missing data for required field.']}},
            'message': 'Validation error',
        }

        rv = client.post(rule, json={'id': 1})
        assert rv.status_code == 422
        assert rv.json == {
            'detail': {'json': {'name': ['Missing data for required field.']}},
            'message': 'Validation error',
        }

        rv = client.post(rule, json={'id': 1, 'name': 'bar'})
        assert rv.status_code == 200
        assert rv.json == {'id': 1, 'name': 'bar'}

        rv = client.post(rule, json={'name': 'bar'})
        assert rv.status_code == 200
        assert rv.json == {'name': 'bar'}

        rv = client.get('/openapi.json')
        assert rv.status_code == 200
        osv.validate(rv.json)
        assert (
            rv.json['paths'][rule]['post']['requestBody']['content']['application/json']['schema'][
                '$ref'
            ]
            == '#/components/schemas/Foo'
        )


def test_input_with_query_location(app, client):
    @app.route('/foo', methods=['POST'])
    @app.input(Foo, location='query', arg_name='foo')
    @app.input(Bar, location='query', arg_name='bar')
    def foo(foo, bar):
        return {'name': foo['name'], 'name2': bar['name2']}

    rv = client.post('/foo')
    assert rv.status_code == 422
    assert rv.json == {
        'detail': {'query': {'name': ['Missing data for required field.']}},
        'message': 'Validation error',
    }

    rv = client.post('/foo?id=1&name=bar')
    assert rv.status_code == 422
    assert rv.json == {
        'detail': {'query': {'name2': ['Missing data for required field.']}},
        'message': 'Validation error',
    }

    rv = client.post('/foo?id=1&name=bar&id2=2&name2=baz')
    assert rv.status_code == 200
    assert rv.json == {'name': 'bar', 'name2': 'baz'}

    rv = client.post('/foo?name=bar&name2=baz')
    assert rv.status_code == 200
    assert rv.json == {'name': 'bar', 'name2': 'baz'}


def test_input_with_form_location(app, client):
    @app.post('/')
    @app.input(Form, location='form')
    def index(form_data):
        return form_data

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert (
        'application/x-www-form-urlencoded'
        in rv.json['paths']['/']['post']['requestBody']['content']
    )
    assert (
        rv.json['paths']['/']['post']['requestBody']['content'][
            'application/x-www-form-urlencoded'
        ]['schema']['$ref']
        == '#/components/schemas/Form'
    )
    assert 'Form' in rv.json['components']['schemas']

    rv = client.post('/', data={'name': 'foo'})
    assert rv.status_code == 200
    assert rv.json == {'name': 'foo'}


def test_input_with_files_location(app, client):
    @app.post('/')
    @app.input(Files, location='files')
    def index(files_data):
        data = {}
        if 'image' in files_data and isinstance(files_data['image'], FileStorage):
            data['image'] = True
        return data

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert 'multipart/form-data' in rv.json['paths']['/']['post']['requestBody']['content']
    assert (
        rv.json['paths']['/']['post']['requestBody']['content']['multipart/form-data']['schema'][
            '$ref'
        ]
        == '#/components/schemas/Files'
    )
    assert 'image' in rv.json['components']['schemas']['Files']['properties']
    assert rv.json['components']['schemas']['Files']['properties']['image']['type'] == 'string'
    assert rv.json['components']['schemas']['Files']['properties']['image']['format'] == 'binary'

    rv = client.post(
        '/',
        data={
            'image': (io.BytesIO(b'test'), 'test.jpg'),
        },
        content_type='multipart/form-data',
    )
    assert rv.status_code == 200
    assert rv.json == {'image': True}


def test_input_with_form_and_files_location(app, client):
    @app.post('/')
    @app.input(FormAndFiles, location='form_and_files')
    def index(form_and_files_data):
        data = {}
        if 'name' in form_and_files_data:
            data['name'] = True
        if 'image' in form_and_files_data and isinstance(form_and_files_data['image'], FileStorage):
            data['image'] = True
        return data

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert 'multipart/form-data' in rv.json['paths']['/']['post']['requestBody']['content']
    assert (
        rv.json['paths']['/']['post']['requestBody']['content']['multipart/form-data']['schema'][
            '$ref'
        ]
        == '#/components/schemas/FormAndFiles'
    )
    assert 'name' in rv.json['components']['schemas']['FormAndFiles']['properties']
    assert 'image' in rv.json['components']['schemas']['FormAndFiles']['properties']
    assert (
        rv.json['components']['schemas']['FormAndFiles']['properties']['image']['type'] == 'string'
    )
    assert (
        rv.json['components']['schemas']['FormAndFiles']['properties']['image']['format']
        == 'binary'
    )

    rv = client.post(
        '/',
        data={'name': 'foo', 'image': (io.BytesIO(b'test'), 'test.jpg')},
        content_type='multipart/form-data',
    )
    assert rv.status_code == 200
    assert rv.json == {'name': True, 'image': True}


def test_input_with_json_or_form_location(app, client):
    @app.post('/')
    @app.input(Form, location='json_or_form')
    def index(json_or_form_data):
        return json_or_form_data

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert (
        'application/x-www-form-urlencoded'
        in rv.json['paths']['/']['post']['requestBody']['content']
    )
    assert 'application/json' in rv.json['paths']['/']['post']['requestBody']['content']
    assert (
        rv.json['paths']['/']['post']['requestBody']['content']['application/json']['schema'][
            '$ref'
        ]
        == '#/components/schemas/Form'
    )
    assert (
        rv.json['paths']['/']['post']['requestBody']['content'][
            'application/x-www-form-urlencoded'
        ]['schema']['$ref']
        == '#/components/schemas/Form'
    )
    assert 'Form' in rv.json['components']['schemas']

    rv = client.post('/', data={'name': 'foo'})
    assert rv.status_code == 200
    assert rv.json == {'name': 'foo'}

    rv = client.post('/', json={'name': 'foo'})
    assert rv.status_code == 200
    assert rv.json == {'name': 'foo'}


def test_input_with_path_location(app, client):
    @app.get('/<image_type>')
    @app.input(EnumPathParameter, location='path')
    def index(image_type, path_data):
        return {'image_type': image_type}

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert '/{image_type}' in rv.json['paths']
    assert len(rv.json['paths']['/{image_type}']['get']['parameters']) == 1
    assert rv.json['paths']['/{image_type}']['get']['parameters'][0]['in'] == 'path'
    assert rv.json['paths']['/{image_type}']['get']['parameters'][0]['name'] == 'image_type'
    assert rv.json['paths']['/{image_type}']['get']['parameters'][0]['schema'] == {
        'type': 'string',
        'enum': ['jpg', 'png', 'tiff', 'webp'],
    }

    rv = client.get('/png')
    assert rv.status_code == 200
    assert rv.json == {'image_type': 'png'}

    rv = client.get('/gif')
    assert rv.status_code == 422
    assert rv.json['message'] == 'Validation error'
    assert 'path' in rv.json['detail']
    assert 'image_type' in rv.json['detail']['path']
    assert rv.json['detail']['path']['image_type'] == ['Must be one of: jpg, png, tiff, webp.']


@pytest.mark.parametrize('location', ['path', 'view_args'])
@pytest.mark.parametrize('schema_type', ['marshmallow', 'pydantic'])
@pytest.mark.parametrize('arg_name', [None, 'item_id'])
def test_input_can_discard_view_args(app, client, location, schema_type, arg_name):
    class ItemSchema(Schema):
        item_id = Integer(required=True)
        action = String(required=True)

    class ItemModel(BaseModel):
        item_id: int
        action: str

    schema = ItemSchema if schema_type == 'marshmallow' else ItemModel
    expected_arg_name = arg_name or f'{location}_data'

    @app.get('/items/<item_id>/<action>')
    @app.input({'detail': String(required=True)}, location='query')
    @app.input(schema, location=location, arg_name=arg_name, discard_view_args=True)
    def item(query_data, **kwargs):
        assert list(kwargs.keys()) == [expected_arg_name]
        parsed = kwargs[expected_arg_name]
        parsed_path = parsed.model_dump() if isinstance(parsed, ItemModel) else parsed
        return {'path': parsed_path, 'query': query_data, 'view_args': request.view_args}

    rv = client.get('/items/42/show?detail=full')
    assert rv.status_code == 200
    assert rv.json == {
        'path': {'item_id': 42, 'action': 'show'},
        'query': {'detail': 'full'},
        'view_args': {'item_id': '42', 'action': 'show'},
    }

    rv = client.get('/items/invalid/show?detail=full')
    assert rv.status_code == 422
    assert 'item_id' in rv.json['detail'][location]

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    params = rv.json['paths']['/items/{item_id}/{action}']['get']['parameters']
    assert {(p['in'], p['name']) for p in params} == {
        ('path', 'item_id'),
        ('path', 'action'),
        ('query', 'detail'),
    }


@pytest.mark.parametrize('location', ['path', 'view_args'])
@pytest.mark.parametrize('schema_type', ['marshmallow', 'pydantic'])
def test_discard_view_args_preserves_outer_input_with_same_arg_name(
    app, client, location, schema_type
):
    class ItemSchema(Schema):
        item_id = Integer(required=True)
        action = String(required=True)

    class ItemModel(BaseModel):
        item_id: int
        action: str

    schema = ItemSchema if schema_type == 'marshmallow' else ItemModel

    @app.get('/items/<item_id>/<action>')
    @app.input({'detail': String(required=True)}, location='query', arg_name='action')
    @app.input(schema, location=location, arg_name='parsed_path', discard_view_args=True)
    def item(action, parsed_path):
        parsed = parsed_path.model_dump() if isinstance(parsed_path, ItemModel) else parsed_path
        return {'path': parsed, 'query_action': action, 'view_args': request.view_args}

    rv = client.get('/items/42/show?detail=full')
    assert rv.status_code == 200
    assert rv.json == {
        'path': {'item_id': 42, 'action': 'show'},
        'query_action': {'detail': 'full'},
        'view_args': {'item_id': '42', 'action': 'show'},
    }


def test_discard_view_args_stacked_above_other_input(app, client):
    class ItemSchema(Schema):
        item_id = Integer(required=True)
        action = String(required=True)

    @app.get('/items/<item_id>/<action>')
    @app.input(ItemSchema, location='path', discard_view_args=True)
    @app.input({'detail': String(required=True)}, location='query', arg_name='action')
    def item(path_data, action):
        return {'path': path_data, 'query_action': action}

    rv = client.get('/items/42/show?detail=full')
    assert rv.status_code == 200
    assert rv.json == {
        'path': {'item_id': 42, 'action': 'show'},
        'query_action': {'detail': 'full'},
    }


def test_discard_view_args_method_view(app, client):
    class ItemSchema(Schema):
        item_id = Integer(required=True)
        action = String(required=True)

    @app.route('/items/<item_id>/<action>')
    class ItemView(MethodView):
        @app.input(ItemSchema, location='path', discard_view_args=True)
        def get(self, path_data):
            return {'path': path_data}

        def delete(self, item_id, action):
            return {'item_id': item_id, 'action': action}

    rv = client.get('/items/42/show')
    assert rv.status_code == 200
    assert rv.json == {'path': {'item_id': 42, 'action': 'show'}}

    rv = client.delete('/items/42/show')
    assert rv.status_code == 200
    assert rv.json == {'item_id': '42', 'action': 'show'}


def test_discard_view_args_method_view_class_decorators(app, client):
    class ItemSchema(Schema):
        item_id = Integer(required=True)
        action = String(required=True)

    @app.route('/class-items/<item_id>/<action>')
    class ClassItemView(MethodView):
        decorators = [app.input(ItemSchema, location='path', discard_view_args=True)]

        def get(self, path_data):
            return {'path': path_data}

    rv = client.get('/class-items/7/edit')
    assert rv.status_code == 200
    assert rv.json == {'path': {'item_id': 7, 'action': 'edit'}}

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    params = rv.json['paths']['/class-items/{item_id}/{action}']['get']['parameters']
    assert {(p['in'], p['name']) for p in params} == {('path', 'item_id'), ('path', 'action')}


def test_discard_view_args_blueprint(app, client):
    class OrgItemSchema(Schema):
        org_id = String(required=True)
        item_id = Integer(required=True)

    bp = APIBlueprint('org', __name__, url_prefix='/orgs/<org_id>')

    @bp.get('/items/<int:item_id>')
    @bp.input(OrgItemSchema, location='path', discard_view_args=True)
    def get_item(path_data):
        return {'path': path_data, 'view_args': request.view_args}

    app.register_blueprint(bp)

    rv = client.get('/orgs/acme/items/7')
    assert rv.status_code == 200
    assert rv.json == {
        'path': {'org_id': 'acme', 'item_id': 7},
        'view_args': {'org_id': 'acme', 'item_id': 7},
    }


def test_discard_view_args_async_view(app, client):
    class ItemSchema(Schema):
        item_id = Integer(required=True)
        action = String(required=True)

    @app.get('/items/<item_id>/<action>')
    @app.input(ItemSchema, location='path', discard_view_args=True)
    async def get_item(path_data):
        return {'path': path_data}

    rv = client.get('/items/42/show')
    assert rv.status_code == 200
    assert rv.json == {'path': {'item_id': 42, 'action': 'show'}}


def test_discard_view_args_without_validation(app, client):
    class ItemSchema(Schema):
        item_id = Integer(required=True)
        action = String(required=True)

    @app.get('/items/<item_id>/<action>')
    @app.input(ItemSchema, location='path', validation=False, discard_view_args=True)
    def get_item(path_data):
        return {'path': path_data}

    rv = client.get('/items/not-an-int/show')
    assert rv.status_code == 200
    assert rv.json == {'path': {'item_id': 'not-an-int', 'action': 'show'}}


def test_discard_view_args_multiple_path_inputs(app, client):
    class OrgPath(BaseModel):
        org_id: str

    class ItemPath(BaseModel):
        item_id: int

    @app.get('/orgs/<org_id>/items/<item_id>')
    @app.input(OrgPath, location='path', arg_name='org_path', discard_view_args=True)
    @app.input(ItemPath, location='path', arg_name='item_path', discard_view_args=True)
    def get_item(org_path, item_path):
        return {'org_id': org_path.org_id, 'item_id': item_path.item_id}

    rv = client.get('/orgs/acme/items/7')
    assert rv.status_code == 200
    assert rv.json == {'org_id': 'acme', 'item_id': 7}


def test_discard_view_args_preserves_outer_input_interned_scalar(app, client):
    class ScalarIntQuery(Schema):
        item_id = Integer(required=True)

        @post_load
        def unwrap(self, data, **kwargs):
            return data['item_id']

    class ScalarStrQuery(Schema):
        tag = String(required=True)

        @post_load
        def unwrap(self, data, **kwargs):
            return data['tag']

    class ItemPath(Schema):
        item_id = Integer(required=True)

    class TagPath(Schema):
        tag = String(required=True)

    @app.get('/postload/<int:item_id>')
    @app.input(ScalarIntQuery, location='query', arg_name='item_id')
    @app.input(ItemPath, location='path', discard_view_args=True)
    def get_int(item_id, path_data):
        return {'query_item_id': item_id, 'path_data': path_data}

    @app.get('/postload-str/<tag>')
    @app.input(ScalarStrQuery, location='query', arg_name='tag')
    @app.input(TagPath, location='path', discard_view_args=True)
    def get_str(tag, path_data):
        return {'query_tag': tag, 'path_data': path_data}

    for item_id in (1000, 1):
        rv = client.get(f'/postload/{item_id}?item_id={item_id}')
        assert rv.status_code == 200
        assert rv.json == {
            'query_item_id': item_id,
            'path_data': {'item_id': item_id},
        }

    rv = client.get('/postload-str/a?tag=a')
    assert rv.status_code == 200
    assert rv.json == {'query_tag': 'a', 'path_data': {'tag': 'a'}}


def test_discard_view_args_with_mutated_request_view_args(app, client):
    def coerce(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            request.view_args['item_id'] = int(request.view_args['item_id'])
            return fn(*args, **kwargs)

        return wrapper

    @app.get('/mutated/<item_id>')
    @coerce
    @app.input({'item_id': Integer(required=True)}, location='path', discard_view_args=True)
    def view(path_data):
        return path_data

    rv = client.get('/mutated/42')
    assert rv.status_code == 200
    assert rv.json == {'item_id': 42}


def test_discard_view_args_multiple_path_inputs_with_colliding_arg_name(app, client):
    class OrgPath(BaseModel):
        org_id: str

    class ItemPath(BaseModel):
        item_id: int

    @app.get('/orgs/<org_id>/items/<item_id>')
    @app.input(OrgPath, location='path', arg_name='org_id', discard_view_args=True)
    @app.input(ItemPath, location='path', arg_name='item_path', discard_view_args=True)
    def get_item(org_id, item_path):
        return {'org_id': org_id.org_id, 'item_id': item_path.item_id}

    rv = client.get('/orgs/acme/items/7')
    assert rv.status_code == 200
    assert rv.json == {'org_id': 'acme', 'item_id': 7}


def test_discard_view_args_isolated_across_nested_requests(app, client):
    class ScalarIntQuery(Schema):
        item_id = Integer(required=True)

        @post_load
        def unwrap(self, data, **kwargs):
            return data['item_id']

    class ItemPath(Schema):
        item_id = Integer(required=True)

    @app.get('/inner/<int:item_id>')
    @app.input(ItemPath, location='path', discard_view_args=True)
    def inner(path_data):
        return {'inner_path': path_data}

    @app.get('/outer/<int:item_id>')
    @app.input(ScalarIntQuery, location='query', arg_name='item_id')
    def outer(item_id):
        inner_rv = app.test_client().get('/inner/1')
        assert inner_rv.status_code == 200
        return {'outer_item_id': item_id, 'inner': inner_rv.json}

    rv = client.get('/outer/1?item_id=1')
    assert rv.status_code == 200
    assert rv.json == {
        'outer_item_id': 1,
        'inner': {'inner_path': {'item_id': 1}},
    }


def test_discard_view_args_route_without_view_args(app, client):
    @app.get('/static-items')
    @app.input({'tag': String(load_default='default')}, location='path', discard_view_args=True)
    def static_items(path_data):
        return path_data

    rv = client.get('/static-items')
    assert rv.status_code == 200
    assert rv.json == {'tag': 'default'}


@pytest.mark.parametrize(
    'location',
    ['json', 'query', 'querystring', 'headers', 'cookies', 'form', 'files'],
)
def test_discard_view_args_requires_path_input(app, location):
    with pytest.raises(ValueError):
        app.input(Foo, location=location, discard_view_args=True)


@pytest.mark.parametrize(
    'locations',
    [
        ['files', 'form'],
        ['files', 'json'],
        ['form', 'json'],
        ['form_and_files', 'json'],
        ['form_and_files', 'form'],
        ['form_and_files', 'files'],
        ['json_or_form', 'json'],
        ['json_or_form', 'files'],
        ['json_or_form', 'form'],
        ['json_or_form', 'form_and_files'],
    ],
)
def test_multiple_input_body_location(app, locations):
    arg_name_1 = f'{locations[0]}_data'  # noqa: F841
    arg_name_2 = f'{locations[1]}_data'  # noqa: F841
    with pytest.raises(RuntimeError):

        @app.route('/foo')
        @app.input(Foo, location=locations[0])
        @app.input(Bar, location=locations[1])
        def foo(arg_name_1, arg_name_2):
            pass


def test_input_with_dict_schema(app, client):
    dict_schema = {'name': String(required=True)}

    @app.get('/foo')
    @app.input(dict_schema, location='query')
    def foo(query_data):
        return query_data

    @app.post('/bar')
    @app.input(dict_schema, schema_name='MyName')
    def bar(json_data):
        return json_data

    @app.post('/baz')
    @app.input(dict_schema)
    def baz(json_data):
        return json_data

    @app.post('/spam')
    @app.input(dict_schema)
    def spam(json_data):
        return json_data

    rv = client.get('/foo')
    assert rv.status_code == 422
    assert rv.json == {
        'detail': {'query': {'name': ['Missing data for required field.']}},
        'message': 'Validation error',
    }

    rv = client.get('/foo?name=grey')
    assert rv.status_code == 200
    assert rv.json == {'name': 'grey'}

    rv = client.post('/bar')
    assert rv.status_code == 422
    assert rv.json == {
        'detail': {'json': {'name': ['Missing data for required field.']}},
        'message': 'Validation error',
    }

    rv = client.post('/bar', json={'name': 'grey'})
    assert rv.status_code == 200
    assert rv.json == {'name': 'grey'}

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert rv.json['paths']['/foo']['get']['parameters'][0] == {
        'in': 'query',
        'name': 'name',
        'required': True,
        'schema': {'type': 'string'},
    }
    # TODO check the excess item "'x-scope': ['']" in schema object
    # https://github.com/p1c2u/openapi-spec-validator/issues/53
    assert (
        rv.json['paths']['/bar']['post']['requestBody']['content']['application/json']['schema'][
            '$ref'
        ]
        == '#/components/schemas/MyName'
    )

    # Check schema fields individually to avoid ordering issues
    schema = rv.json['components']['schemas']['MyName']
    assert schema['type'] == 'object'
    assert schema['properties'] == {'name': {'type': 'string'}}
    assert schema['required'] == ['name']
    # In apispec >= 6.8.3, additionalProperties should be False (or omitted, treated as False)
    if APISPEC_VERSION >= Version('6.8.3'):
        assert schema.get('additionalProperties', False) is False
    else:
        assert 'additionalProperties' not in schema
    # default schema name is "Generated"
    assert (
        rv.json['paths']['/baz']['post']['requestBody']['content']['application/json']['schema'][
            '$ref'
        ]
        == '#/components/schemas/GeneratedSchema'
    )
    assert (
        rv.json['paths']['/spam']['post']['requestBody']['content']['application/json']['schema'][
            '$ref'
        ]
        == '#/components/schemas/GeneratedSchema1'
    )


def test_input_body_example(app, client):
    example = {'name': 'foo', 'id': 2}
    examples = {
        'example foo': {'summary': 'an example of foo', 'value': {'name': 'foo', 'id': 1}},
        'example bar': {'summary': 'an example of bar', 'value': {'name': 'bar', 'id': 2}},
    }

    @app.post('/foo')
    @app.input(Foo, example=example)
    def foo():
        pass

    @app.post('/bar')
    @app.input(Foo, examples=examples)
    def bar():
        pass

    @app.route('/baz')
    class Baz(MethodView):
        @app.input(Foo, example=example)
        def get(self):
            pass

        @app.input(Foo, examples=examples)
        def post(self):
            pass

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    osv.validate(rv.json)
    assert (
        rv.json['paths']['/foo']['post']['requestBody']['content']['application/json']['example']
        == example
    )
    assert (
        rv.json['paths']['/bar']['post']['requestBody']['content']['application/json']['examples']
        == examples
    )

    assert (
        rv.json['paths']['/baz']['get']['requestBody']['content']['application/json']['example']
        == example
    )
    assert (
        rv.json['paths']['/baz']['post']['requestBody']['content']['application/json']['examples']
        == examples
    )


def test_skip_validation(app, client):
    incorrect_json = {'name': 'Kitty', 'category': 'unknown'}

    class PetIn(Schema):
        name = String(required=True, validate=Length(0, 10))
        category = String(required=True, validate=OneOf(['dog', 'cat']))

    @app.patch('/pets_without_validation/<int:pet_id>')
    @app.input(PetIn, validation=False)
    def pets_without_validation(pet_id, json_data):
        return {'pet_id': pet_id, 'json_data': json_data}

    no_validated_rv = client.patch('/pets_without_validation/1', json=incorrect_json)
    assert no_validated_rv.status_code == 200
    assert no_validated_rv.json['json_data']['name'] == 'Kitty'
    assert no_validated_rv.json['json_data']['category'] == 'unknown'

    rv = client.get('/openapi.json')
    assert rv.status_code == 200
    assert (
        rv.json['paths']['/pets_without_validation/{pet_id}']['patch']['requestBody']['content'][
            'application/json'
        ]['schema']['$ref']
        == '#/components/schemas/PetIn'
    )
    assert 'PetIn' in rv.json['components']['schemas']


@pytest.mark.parametrize('validation', [True, False])
@pytest.mark.parametrize('payload', [[], [{'bar': 'baz'}], [{'qux': 'baz'}]])
def test_skip_validation_list_input(app, client, validation, payload):
    class FooIn(Schema):
        bar = String(required=True)

    @app.put('/foo/bulk')
    @app.input(FooIn(many=True), validation=validation)
    def bulk_put_foo(json_data):
        return json_data

    rv = client.put('/foo/bulk', json=payload)
    if validation and payload and 'bar' not in payload[0]:
        assert rv.status_code == 422
    else:
        assert rv.status_code == 200
        assert rv.json == payload


@pytest.mark.parametrize('validation', [True, False])
@pytest.mark.parametrize('payload', [{}, {'bar': 'qux'}])
def test_skip_validation_arg_name(app, client, validation, payload):
    class FooIn(Schema):
        bar = String(required=True)

    @app.post('/foo')
    @app.input(FooIn, arg_name='baz', validation=validation)
    def post_foo(baz):
        return baz

    rv = client.post('/foo', json=payload)
    if validation and not payload:
        assert rv.status_code == 422
    else:
        assert rv.status_code == 200
        assert rv.json == payload
