from dishka import Provider, Scope

from ._base import Storage


class StorageProvider(Provider):
    def __init__(self, store: Storage, *, component: str = ""):
        super().__init__(scope=Scope.APP, component=component)
        self.provide(lambda: store, provides=Storage)
