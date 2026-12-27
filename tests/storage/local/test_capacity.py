def test_directory_capacity(tmp_path):
    from papilio_files.storage.local import LocalDir

    (tmp_path / "sample").write_bytes(b"1234")
    folder = LocalDir(tmp_path)
    assert folder.available(quota=10) == 6
    assert folder.available(quota=1) == 0
