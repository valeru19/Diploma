from app.main import app


def test_openapi_delivery_list_exposes_pagination_params() -> None:
    schema = app.openapi()
    get_op = schema["paths"]["/deliveries"]["get"]
    param_names = {p["name"] for p in get_op.get("parameters", [])}
    assert "skip" in param_names
    assert "limit" in param_names


def test_openapi_delivery_list_response_is_page_dto() -> None:
    schema = app.openapi()
    get_op = schema["paths"]["/deliveries"]["get"]
    body = get_op["responses"]["200"]["content"]["application/json"]["schema"]
    ref = body.get("$ref")
    if ref is None and "allOf" in body:
        ref = body["allOf"][0].get("$ref")
    assert ref is not None
    name = ref.split("/")[-1]
    page_schema = schema["components"]["schemas"][name]
    props = page_schema.get("properties", {})
    assert "items" in props
    assert "total" in props
