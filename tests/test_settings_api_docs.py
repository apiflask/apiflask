import pytest

from apiflask import APIFlask


def test_docs_favicon(app, client):
    app.config['DOCS_FAVICON'] = '/my-favicon.png'

    rv = client.get('/docs')
    assert rv.status_code == 200
    assert b'href="/my-favicon.png"' in rv.data


@pytest.mark.parametrize('config_value', [True, False])
def test_docs_use_google_font(client, config_value):
    app = APIFlask(__name__, docs_ui='redoc')
    app.config['REDOC_USE_GOOGLE_FONT'] = config_value
    client = app.test_client()

    rv = client.get('/docs')
    assert rv.status_code == 200
    assert bool(b'fonts.googleapis.com' in rv.data) is config_value


@pytest.mark.parametrize(
    'redoc_js, use_google_font',
    [
        # Redoc 3 (the default) doesn't use the fonts
        (None, False),
        # a custom URL may be Redoc 2, which uses them
        ('https://cdn.example.com/redoc.js', True),
    ],
)
def test_redoc_google_font_default(redoc_js, use_google_font):
    app = APIFlask(__name__, docs_ui='redoc')
    if redoc_js is not None:
        app.config['REDOC_STANDALONE_JS'] = redoc_js

    rv = app.test_client().get('/docs')
    assert rv.status_code == 200
    assert bool(b'fonts.googleapis.com' in rv.data) is use_google_font


def test_redoc_standalone_js(client):
    app = APIFlask(__name__, docs_ui='redoc')
    app.config['REDOC_STANDALONE_JS'] = 'https://cdn.example.com/redoc.js'
    client = app.test_client()

    rv = client.get('/docs')
    assert rv.status_code == 200
    assert b'src="https://cdn.example.com/redoc.js"' in rv.data


@pytest.mark.parametrize(
    'redoc_js, js_module, expected',
    [
        (None, None, True),
        (None, True, True),
        (None, False, False),
        ('https://cdn.example.com/redoc.js', None, False),
        ('https://cdn.example.com/redoc.js', True, True),
        ('https://cdn.example.com/redoc.js', False, False),
    ],
)
def test_redoc_standalone_js_module(redoc_js, js_module, expected):
    app = APIFlask(__name__, docs_ui='redoc')
    if redoc_js is not None:
        app.config['REDOC_STANDALONE_JS'] = redoc_js
    app.config['REDOC_STANDALONE_JS_MODULE'] = js_module
    app.config['REDOC_STANDALONE_JS_INTEGRITY'] = 'sha384-abc+/='

    rv = app.test_client().get('/docs')
    assert rv.status_code == 200
    src = app.config['REDOC_STANDALONE_JS']
    tag = f'src="{src}" integrity="sha384-abc+/=" crossorigin="anonymous"> </script>'
    assert b'Redoc.init(' in rv.data
    if expected:
        # Redoc 3 has no global `Redoc` object, so the inline module imports it
        assert f'<script type="module" {tag}'.encode() in rv.data
        assert b'<script type="module">' in rv.data
        assert f'await import(new URL("{src}", document.baseURI));'.encode() in rv.data
    else:
        assert f'<script {tag}'.encode() in rv.data
        assert b'type="module"' not in rv.data
        assert b'import(' not in rv.data


def test_redoc_template_rendered_in_custom_view():
    from flask import render_template_string

    from apiflask.ui_templates import redoc_template

    app = APIFlask(__name__)

    @app.route('/redoc')
    def my_redoc():
        return render_template_string(redoc_template, title='My API', version='1.0')

    rv = app.test_client().get('/redoc')
    assert rv.status_code == 200
    assert b'<title>My API 1.0 - Redoc</title>' in rv.data
    assert b'<script type="module" src="https://cdn.redoc.ly/redoc/v3.x/' in rv.data


@pytest.mark.parametrize('js_module', [True, False])
@pytest.mark.parametrize('config_value', [{}, {'disableSearch': True, 'hideLoading': True}])
def test_redoc_config(client, config_value, js_module):
    app = APIFlask(__name__, docs_ui='redoc')
    app.config['REDOC_STANDALONE_JS_MODULE'] = js_module
    app.config['REDOC_CONFIG'] = config_value
    client = app.test_client()

    rv = client.get('/docs')
    assert rv.status_code == 200
    if config_value == {}:
        assert b'{},' in rv.data
    else:
        assert b'"disableSearch": true' in rv.data
        assert b'"hideLoading": true' in rv.data


def test_swagger_ui_resources(app, client):
    app.config['SWAGGER_UI_CSS'] = 'https://cdn.example.com/swagger-ui.css'
    app.config['SWAGGER_UI_BUNDLE_JS'] = 'https://cdn.example.com/swagger-ui.bundle.js'
    app.config['SWAGGER_UI_STANDALONE_PRESET_JS'] = 'https://cdn.example.com/swagger-ui.preset.js'

    rv = client.get('/docs')
    assert rv.status_code == 200
    assert b'href="https://cdn.example.com/swagger-ui.css"' in rv.data
    assert b'src="https://cdn.example.com/swagger-ui.bundle.js"' in rv.data
    assert b'src="https://cdn.example.com/swagger-ui.preset.js"' in rv.data


def test_swagger_ui_layout(app, client):
    app.config['SWAGGER_UI_LAYOUT'] = 'StandaloneLayout'

    rv = client.get('/docs')
    assert rv.status_code == 200
    assert b'StandaloneLayout' in rv.data
    assert b'BaseLayout' not in rv.data


def test_swagger_ui_config(app, client):
    app.config['SWAGGER_UI_CONFIG'] = {'deepLinking': False, 'layout': 'StandaloneLayout'}

    rv = client.get('/docs')
    assert rv.status_code == 200
    assert b'"deepLinking": false' in rv.data
    assert b'"layout": "StandaloneLayout"' in rv.data


def test_swagger_ui_oauth_config(app, client):
    app.config['SWAGGER_UI_OAUTH_CONFIG'] = {
        'clientId': 'foo',
        'usePkceWithAuthorizationCodeGrant': True,
    }

    rv = client.get('/docs')
    assert rv.status_code == 200
    assert b'ui.initOAuth(' in rv.data
    assert b'"clientId": "foo"' in rv.data
    assert b'"usePkceWithAuthorizationCodeGrant": true' in rv.data


def test_elements_config():
    app = APIFlask(__name__, docs_ui='elements')

    rv = app.test_client().get('/docs')
    assert rv.status_code == 200
    # test default router
    assert b'router="hash"' in rv.data

    app.config['ELEMENTS_CONFIG'] = {'hideTryIt': False, 'router': 'memory'}

    rv = app.test_client().get('/docs')
    assert rv.status_code == 200
    assert b'hideTryIt=false' in rv.data
    assert b'router="memory"' in rv.data


def test_elements_layout():
    app = APIFlask(__name__, docs_ui='elements')
    app.config['ELEMENTS_LAYOUT'] = 'stacked'

    rv = app.test_client().get('/docs')
    assert rv.status_code == 200
    assert b'layout="stacked"' in rv.data
    assert b'layout="sidebar"' not in rv.data


def test_elements_resources():
    app = APIFlask(__name__, docs_ui='elements')
    app.config['ELEMENTS_CSS'] = 'https://cdn.example.com/elements.css'
    app.config['ELEMENTS_JS'] = 'https://cdn.example.com/elements.js'

    rv = app.test_client().get('/docs')
    assert rv.status_code == 200
    assert b'href="https://cdn.example.com/elements.css"' in rv.data
    assert b'src="https://cdn.example.com/elements.js"' in rv.data


def test_rapidoc_config():
    app = APIFlask(__name__, docs_ui='rapidoc')
    app.config['RAPIDOC_CONFIG'] = {'update-route': False, 'layout': 'row'}

    rv = app.test_client().get('/docs')
    assert rv.status_code == 200
    assert b'update-route=false' in rv.data
    assert b'layout="row"' in rv.data


def test_rapidoc_theme():
    app = APIFlask(__name__, docs_ui='rapidoc')
    app.config['RAPIDOC_THEME'] = 'dark'

    rv = app.test_client().get('/docs')
    assert rv.status_code == 200
    assert b'theme="dark"' in rv.data
    assert b'theme="light"' not in rv.data


def test_rapidoc_resources():
    app = APIFlask(__name__, docs_ui='rapidoc')
    app.config['RAPIDOC_JS'] = 'https://cdn.example.com/rapidoc.js'

    rv = app.test_client().get('/docs')
    assert rv.status_code == 200
    assert b'src="https://cdn.example.com/rapidoc.js"' in rv.data


def test_rapipdf_config():
    app = APIFlask(__name__, docs_ui='rapipdf')
    app.config['RAPIPDF_CONFIG'] = {'include-example': True, 'button-label': 'Generate!'}

    rv = app.test_client().get('/docs')
    assert rv.status_code == 200
    assert b'include-example=true' in rv.data
    assert b'button-label="Generate!"' in rv.data


def test_rapipdf_resources():
    app = APIFlask(__name__, docs_ui='rapipdf')
    client = app.test_client()
    app.config['RAPIPDF_JS'] = 'https://cdn.example.com/rapipdf.js'

    rv = client.get('/docs')
    assert rv.status_code == 200
    assert b'src="https://cdn.example.com/rapipdf.js"' in rv.data


@pytest.mark.parametrize(
    'ui_name, config_name, attr',
    [
        ('redoc', 'REDOC_STANDALONE_JS', 'src'),
        ('swagger-ui', 'SWAGGER_UI_CSS', 'href'),
        ('swagger-ui', 'SWAGGER_UI_BUNDLE_JS', 'src'),
        ('swagger-ui', 'SWAGGER_UI_STANDALONE_PRESET_JS', 'src'),
        ('elements', 'ELEMENTS_JS', 'src'),
        ('elements', 'ELEMENTS_CSS', 'href'),
        ('rapidoc', 'RAPIDOC_JS', 'src'),
        ('rapipdf', 'RAPIPDF_JS', 'src'),
    ],
)
def test_docs_resources_integrity(ui_name, config_name, attr):
    app = APIFlask(__name__, docs_ui=ui_name)
    app.config[config_name] = 'https://cdn.example.com/resource'
    client = app.test_client()

    rv = client.get('/docs')
    assert rv.status_code == 200
    assert f'{attr}="https://cdn.example.com/resource">'.encode() in rv.data
    assert b'integrity=' not in rv.data
    assert b'crossorigin=' not in rv.data

    app.config[f'{config_name}_INTEGRITY'] = 'sha384-abc+/='
    rv = client.get('/docs')
    assert rv.status_code == 200
    assert (
        f'{attr}="https://cdn.example.com/resource" integrity="sha384-abc+/=" '
        'crossorigin="anonymous">'
    ).encode() in rv.data
    assert rv.data.count(b'integrity=') == 1
