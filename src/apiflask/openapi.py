from __future__ import annotations

import ast
import typing as t

from .types import HTTPAuthType

if t.TYPE_CHECKING:  # pragma: no cover
    from .blueprint import APIBlueprint


default_bypassed_endpoints: list[str] = [
    'static',
    'openapi.spec',
    'openapi.docs',
    'openapi.redoc',
    'openapi.swagger_ui_oauth_redirect',
    '_debug_toolbar.static',  # Flask-DebugToolbar
]


def get_tag(blueprint: APIBlueprint, blueprint_name: str) -> dict[str, t.Any]:
    """Get tag from blueprint object."""
    tag: dict[str, t.Any]
    if blueprint.tag is not None:
        if isinstance(blueprint.tag, dict):
            tag = blueprint.tag
        else:
            tag = {'name': blueprint.tag}
    else:
        tag = {'name': blueprint_name.title()}
    return tag


def get_operation_tags(blueprint: APIBlueprint, blueprint_name: str) -> list[str]:
    """Get operation tag from blueprint object."""
    tags: list[str]
    if blueprint.tag is not None:
        if isinstance(blueprint.tag, dict):
            tags = [blueprint.tag['name']]
        else:
            tags = [blueprint.tag]
    else:
        tags = [blueprint_name.title()]
    return tags


def get_security_and_security_schemes(
    auth_names: list[str], auth_schemes: list[HTTPAuthType]
) -> tuple[dict[HTTPAuthType, str], dict[str, dict[str, str]]]:
    """Make security and security schemes from given auth names and schemes."""
    security: dict[HTTPAuthType, str] = {}
    security_schemes: dict[str, dict[str, str]] = {}
    for name, auth in zip(auth_names, auth_schemes):  # noqa: B905
        security[auth] = name
        security_schemes[name] = auth.get_security_scheme()
    return security, security_schemes


def get_path_summary(func: t.Callable, fallback: str | None = None) -> str:
    """Get path summary from the name or docstring of the view function."""
    summary: str
    docs: list = (func.__doc__ or '').strip().split('\n')
    if docs[0]:
        # Use the first line of docstring
        summary = docs[0]
    else:
        # Use the function name
        summary = fallback or ' '.join(func.__name__.split('_')).title()
    return summary


def get_path_description(func: t.Callable) -> str:
    """Get path description from the docstring of the view function."""
    docs = (func.__doc__ or '').strip().split('\n')
    if len(docs) > 1:
        # use the remain lines of docstring as description
        return '\n'.join(docs[1:]).strip()
    return ''


def _parse_converter(argument_type: str) -> tuple[str, list[t.Any], dict[str, t.Any]]:
    """Split a Flask/Werkzeug converter such as ``int(min=1):`` into parts."""
    converter = argument_type.removesuffix(':')
    name, separator, rest = converter.partition('(')
    if not separator:
        return converter, [], {}
    args_source = rest.removesuffix(')')
    try:
        call = ast.parse(f'converter({args_source})', mode='eval').body
    except SyntaxError:
        return name, [], {}
    if not isinstance(call, ast.Call):
        return name, [], {}
    args: list[t.Any] = []
    for node in call.args:
        try:
            args.append(ast.literal_eval(node))
        except (ValueError, SyntaxError):
            # Werkzeug's ``any`` converter takes bare words, e.g. any(red, blue).
            if isinstance(node, ast.Name):
                args.append(node.id)
    kwargs: dict[str, t.Any] = {}
    for keyword in call.keywords:
        if keyword.arg is None:
            continue
        try:
            kwargs[keyword.arg] = ast.literal_eval(keyword.value)
        except (ValueError, SyntaxError):
            continue
    return name, args, kwargs


def get_argument(argument_type: str, argument_name: str) -> dict[str, t.Any]:
    """Make argument from given type and name.

    *Version Changed: 3.2.0*

    - Recognize converters with arguments, such as ``int(min=1)``, and
      describe ``uuid`` and ``any`` converters in the generated schema.
    """
    argument: dict[str, t.Any] = {
        'in': 'path',
        'name': argument_name,
    }
    converter, args, kwargs = _parse_converter(argument_type)
    schema: dict[str, t.Any]
    if converter == 'int':
        schema = {'type': 'integer'}
    elif converter == 'float':
        schema = {'type': 'number'}
    elif converter == 'uuid':
        schema = {'type': 'string', 'format': 'uuid'}
    elif converter == 'any':
        schema = {'type': 'string', 'enum': [str(arg) for arg in args]}
    else:
        schema = {'type': 'string'}
    if converter in ('int', 'float'):
        if isinstance(kwargs.get('min'), (int, float)):
            schema['minimum'] = kwargs['min']
        if isinstance(kwargs.get('max'), (int, float)):
            schema['maximum'] = kwargs['max']
    if converter == 'string':
        if isinstance(kwargs.get('length'), int):
            schema['minLength'] = kwargs['length']
            schema['maxLength'] = kwargs['length']
        if isinstance(kwargs.get('minlength'), int):
            schema['minLength'] = kwargs['minlength']
        if isinstance(kwargs.get('maxlength'), int):
            schema['maxLength'] = kwargs['maxlength']
    argument['schema'] = schema
    return argument


def get_default_response() -> dict[str, t.Any]:
    """Get a default 200 response object."""
    default_response = {
        'schema': {},
        'status_code': 200,
        'description': None,
        'example': None,
        'examples': None,
        'links': None,
        'content_type': 'application/json',
        'headers': None,
    }
    return default_response
