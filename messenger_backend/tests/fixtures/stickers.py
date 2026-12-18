"""Фикстуры стикеров"""

import pytest


@pytest.fixture
async def created_sticker_pack(test_db):
    """Стикерпак"""
    from src.crud import StickerCRUD
    from src.schemas import CreateStickerPackRequest
    from tests.fixtures.data import StickerDataFactory

    pack_data = StickerDataFactory.sticker_pack_data()
    async with test_db.session_factory() as session:
        return await StickerCRUD.create_sticker_pack(
            CreateStickerPackRequest(**pack_data), session
        )


@pytest.fixture
async def created_sticker(test_db, created_sticker_pack):
    """Стикер (в стикерпаке created_sticker_pack)"""
    from src.crud import StickerCRUD
    from src.schemas import CreateStickerRequest
    from tests.fixtures.data import StickerDataFactory

    sticker_data = StickerDataFactory.sticker_data()
    sticker_data["pack_id"] = created_sticker_pack.id
    async with test_db.session_factory() as session:
        return await StickerCRUD.create_sticker(
            CreateStickerRequest(**sticker_data), session
        )
