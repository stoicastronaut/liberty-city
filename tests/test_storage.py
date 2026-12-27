import pytest
from PIL import Image

from photobooth.storage import Storage


def test_new_photo_paths_use_mode_subfolders(tmp_path):
    storage = Storage(tmp_path / "data")

    gta_photo = storage.new_photo_path("gta")
    classic_photo = storage.new_photo_path("photoboot-classic")

    assert gta_photo.parent == storage.photos_dir / "gta"
    assert classic_photo.parent == storage.photos_dir / "photoboot-classic"
    assert gta_photo.parent.is_dir()
    assert classic_photo.parent.is_dir()
    assert "_gta_" in gta_photo.name
    assert "_photoboot-classic_" in classic_photo.name


def test_new_collage_path_uses_mode_collage_folder(tmp_path):
    storage = Storage(tmp_path / "data")

    collage = storage.new_collage_path("photoboot-classic")

    assert collage.parent == storage.photos_dir / "photoboot-classic" / "collage"
    assert collage.parent.is_dir()
    assert storage.photos_dir in collage.parents
    assert "_photoboot-classic_collage_" in collage.name


@pytest.mark.parametrize("mode_id", ["", ".", "..", "../gta", "gta/other", "/tmp/gta"])
def test_mode_id_cannot_escape_storage_directories(tmp_path, mode_id):
    storage = Storage(tmp_path / "data")

    with pytest.raises(ValueError, match="single path component"):
        storage.new_photo_path(mode_id)
    with pytest.raises(ValueError, match="single path component"):
        storage.new_collage_path(mode_id)


@pytest.mark.parametrize(
    "subfolder", ["", ".", "..", "../outside", "gta/other", "/tmp/outside", "..\\outside"]
)
def test_mode_subfolders_cannot_escape_storage_directories(tmp_path, subfolder):
    storage = Storage(tmp_path / "data")

    with pytest.raises(ValueError, match="single path component"):
        storage.mode_dir("gta", subfolder)


def test_save_collage_stacks_photographs_vertically_in_order(tmp_path):
    storage = Storage(tmp_path / "data")
    colors = [(240, 20, 20), (20, 220, 20), (20, 20, 240)]
    paths = []
    for index, color in enumerate(colors):
        path = tmp_path / f"photo-{index}.jpg"
        Image.new("RGB", (60, 30), color).save(path)
        paths.append(path)

    collage_path = storage.save_collage("photoboot-classic", paths)

    assert collage_path.parent == storage.photos_dir / "photoboot-classic" / "collage"
    assert [path.name for path in collage_path.parent.iterdir()] == [collage_path.name]
    with Image.open(collage_path) as collage:
        assert collage.format == "JPEG"
        assert collage.size == (92, 138)
        assert collage.height > collage.width
        red, green, blue = [
            collage.getpixel((collage.width // 2, y)) for y in (31, 69, 107)
        ]
        assert red[0] > 200 and red[1] < 80 and red[2] < 80
        assert green[1] > 180 and green[0] < 80 and green[2] < 80
        assert blue[2] > 200 and blue[0] < 80 and blue[1] < 80


def test_save_collage_requires_a_photograph(tmp_path):
    storage = Storage(tmp_path / "data")

    with pytest.raises(ValueError, match="at least one photo"):
        storage.save_collage("photoboot-classic", [])
