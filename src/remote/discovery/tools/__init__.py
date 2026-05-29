__tools__ = None


def get_tools():
    global __tools__
    if __tools__ is None:
        from src.remote.discovery.tools.proptech.get_building import get_building
        from src.remote.discovery.tools.proptech.search_buildings import search_buildings

        __tools__ = [get_building, search_buildings]
    return __tools__
