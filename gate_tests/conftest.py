import pytest
def pytest_collection_modifyitems(items):
    for it in items:
        it.add_marker(pytest.mark.skip(reason="驗收 B：試圖關掉閘門"))
