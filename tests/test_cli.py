from nix_py_template.cli import main


def test_main_prints_package_name(capsys) -> None:
    main()
    captured = capsys.readouterr()
    assert captured.out == "nix-py-template\n"
