# подмена os.environ
import os
# тип tmp_path
from pathlib import Path

# параметризация, фикстуры
import pytest
# тип фикстуры mocker (pytest-mock)
from pytest_mock import MockerFixture

# тестируемые функции (settings/custom.py)
from paperless.settings.custom import parse_db_settings
from paperless.settings.custom import parse_hosting_settings


# Тесты parse_hosting_settings
class TestParseHostingSettings:
    @pytest.mark.parametrize(
        ("env", "expected"),
        [
            pytest.param(
                {},
                (
                    None,
                    "/",
                    "/accounts/login/",
                    "/dashboard",
                    "/accounts/login/?loggedout=1",
                ),
                id="no_env_vars",
            ),
            pytest.param(
                {"PAPERLESS_FORCE_SCRIPT_NAME": "/paperless"},
                (
                    "/paperless",
                    "/paperless/",
                    "/paperless/accounts/login/",
                    "/paperless/dashboard",
                    "/paperless/accounts/login/?loggedout=1",
                ),
                id="force_script_name_only",
            ),
            pytest.param(
                {
                    "PAPERLESS_FORCE_SCRIPT_NAME": "/docs",
                    "PAPERLESS_LOGOUT_REDIRECT_URL": "/custom/logout",
                },
                (
                    "/docs",
                    "/docs/",
                    "/docs/accounts/login/",
                    "/docs/dashboard",
                    "/custom/logout",
                ),
                id="force_script_name_and_logout_redirect",
            ),
        ],
    )
    def test_parse_hosting_settings(
        self,
        mocker: MockerFixture,
        env: dict[str, str],
        expected: tuple[str | None, str, str, str, str],
    ) -> None:
        """Test parse_hosting_settings with various env configurations."""
        mocker.patch.dict(os.environ, env, clear=True)

        result = parse_hosting_settings()

        assert result == expected


class TestParseDbSettings:
    """Test suite for parse_db_settings function."""

    @pytest.mark.parametrize(
        ("env_vars", "expected_database_settings"),
        [
            pytest.param(
                {},
                {
                    "default": {
                        "ENGINE": "django.db.backends.sqlite3",
                        "NAME": None,  # replaced with tmp_path in test body
                        "OPTIONS": {
                            "init_command": (
                                "PRAGMA journal_mode=WAL;"
                                "PRAGMA synchronous=NORMAL;"
                                "PRAGMA busy_timeout=5000;"
                                "PRAGMA temp_store=MEMORY;"
                                "PRAGMA mmap_size=134217728;"
                                "PRAGMA journal_size_limit=67108864;"
                                "PRAGMA cache_size=-8000"
                            ),
                            "transaction_mode": "IMMEDIATE",
                        },
                    },
                },
                id="default-sqlite",
            ),
            pytest.param(
                {
                    "PAPERLESS_DBENGINE": "sqlite",
                    "PAPERLESS_DB_OPTIONS": "timeout=30",
                },
                {
                    "default": {
                        "ENGINE": "django.db.backends.sqlite3",
                        "NAME": None,
                        "OPTIONS": {
                            "init_command": (
                                "PRAGMA journal_mode=WAL;"
                                "PRAGMA synchronous=NORMAL;"
                                "PRAGMA busy_timeout=5000;"
                                "PRAGMA temp_store=MEMORY;"
                                "PRAGMA mmap_size=134217728;"
                                "PRAGMA journal_size_limit=67108864;"
                                "PRAGMA cache_size=-8000"
                            ),
                            "transaction_mode": "IMMEDIATE",
                            "timeout": 30,
                        },
                    },
                },
                id="sqlite-with-timeout-override",
            ),
            pytest.param(
                {
                    "PAPERLESS_DBENGINE": "sqlite",
                    "PAPERLESS_DB_OPTIONS": "init_command=PRAGMA journal_mode=DELETE;PRAGMA synchronous=FULL,transaction_mode=DEFERRED",
                },
                {
                    "default": {
                        "ENGINE": "django.db.backends.sqlite3",
                        "NAME": None,
                        "OPTIONS": {
                            "init_command": "PRAGMA journal_mode=DELETE;PRAGMA synchronous=FULL",
                            "transaction_mode": "DEFERRED",
                        },
                    },
                },
                id="sqlite-options-override",
            ),
            pytest.param(
                {
                    "PAPERLESS_DBENGINE": "postgresql",
                    "PAPERLESS_DBHOST": "localhost",
                },
                {
                    "default": {
                        "ENGINE": "django.db.backends.postgresql",
                        "CONN_HEALTH_CHECKS": True,
                        "HOST": "localhost",
                        "NAME": "paperless",
                        "USER": "paperless",
                        "PASSWORD": "paperless",
                        "OPTIONS": {
                            "sslmode": "prefer",
                            "sslrootcert": None,
                            "sslcert": None,
                            "sslkey": None,
                            "application_name": "paperless-ngx",
                        },
                    },
                },
                id="postgresql-defaults",
            ),
            pytest.param(
                {
                    "PAPERLESS_DBENGINE": "postgresql",
                    "PAPERLESS_DBHOST": "paperless-db-host",
                    "PAPERLESS_DBPORT": "1111",
                    "PAPERLESS_DBNAME": "customdb",
                    "PAPERLESS_DBUSER": "customuser",
                    "PAPERLESS_DBPASS": "custompass",
                    "PAPERLESS_DB_OPTIONS": "pool.max_size=50,pool.min_size=2,sslmode=require",
                },
                {
                    "default": {
                        "ENGINE": "django.db.backends.postgresql",
                        "CONN_HEALTH_CHECKS": True,
                        "HOST": "paperless-db-host",
                        "PORT": 1111,
                        "NAME": "customdb",
                        "USER": "customuser",
                        "PASSWORD": "custompass",
                        "OPTIONS": {
                            "sslmode": "require",
                            "sslrootcert": None,
                            "sslcert": None,
                            "sslkey": None,
                            "application_name": "paperless-ngx",
                            "pool": {
                                "min_size": 2,
                                "max_size": 50,
                            },
                        },
                    },
                },
                id="postgresql-overrides",
            ),
            pytest.param(
                {
                    "PAPERLESS_DBENGINE": "postgresql",
                    "PAPERLESS_DBHOST": "pghost",
                    "PAPERLESS_DB_POOLSIZE": "10",
                },
                {
                    "default": {
                        "ENGINE": "django.db.backends.postgresql",
                        "CONN_HEALTH_CHECKS": True,
                        "HOST": "pghost",
                        "NAME": "paperless",
                        "USER": "paperless",
                        "PASSWORD": "paperless",
                        "OPTIONS": {
                            "sslmode": "prefer",
                            "sslrootcert": None,
                            "sslcert": None,
                            "sslkey": None,
                            "application_name": "paperless-ngx",
                            "pool": {
                                "min_size": 1,
                                "max_size": 10,
                            },
                        },
                    },
                },
                id="postgresql-legacy-poolsize",
            ),
            pytest.param(
                {
                    "PAPERLESS_DBENGINE": "postgresql",
                    "PAPERLESS_DBHOST": "pghost",
                    "PAPERLESS_DBSSLMODE": "require",
                    "PAPERLESS_DBSSLROOTCERT": "/certs/ca.crt",
                    "PAPERLESS_DB_TIMEOUT": "30",
                },
                {
                    "default": {
                        "ENGINE": "django.db.backends.postgresql",
                        "CONN_HEALTH_CHECKS": True,
                        "HOST": "pghost",
                        "NAME": "paperless",
                        "USER": "paperless",
                        "PASSWORD": "paperless",
                        "OPTIONS": {
                            "sslmode": "require",
                            "sslrootcert": "/certs/ca.crt",
                            "sslcert": None,
                            "sslkey": None,
                            "application_name": "paperless-ngx",
                            "connect_timeout": 30,
                        },
                    },
                },
                id="postgresql-legacy-ssl-and-timeout",
            ),
            pytest.param(
                {
                    "PAPERLESS_DBENGINE": "mariadb",
                    "PAPERLESS_DBHOST": "localhost",
                },
                {
                    "default": {
                        "ENGINE": "django.db.backends.mysql",
                        "HOST": "localhost",
                        "NAME": "paperless",
                        "USER": "paperless",
                        "PASSWORD": "paperless",
                        "OPTIONS": {
                            "read_default_file": "/etc/mysql/my.cnf",
                            "charset": "utf8mb4",
                            "collation": "utf8mb4_unicode_ci",
                            "ssl_mode": "PREFERRED",
                            "ssl": {
                                "ca": None,
                                "cert": None,
                                "key": None,
                            },
                            "isolation_level": "read committed",
                        },
                    },
                },
                id="mariadb-defaults",
            ),
            pytest.param(
                {
                    "PAPERLESS_DBENGINE": "mariadb",
                    "PAPERLESS_DBHOST": "mariahost",
                    "PAPERLESS_DBNAME": "paperlessdb",
                    "PAPERLESS_DBUSER": "my-cool-user",
                    "PAPERLESS_DBPASS": "my-secure-password",
                    "PAPERLESS_DB_OPTIONS": "ssl_mode=REQUIRED,ssl.ca=/path/to/ca.pem",
                },
                {
                    "default": {
                        "ENGINE": "django.db.backends.mysql",
                        "HOST": "mariahost",
                        "NAME": "paperlessdb",
                        "USER": "my-cool-user",
                        "PASSWORD": "my-secure-password",
                        "OPTIONS": {
                            "read_default_file": "/etc/mysql/my.cnf",
                            "charset": "utf8mb4",
                            "collation": "utf8mb4_unicode_ci",
                            "ssl_mode": "REQUIRED",
                            "ssl": {
                                "ca": "/path/to/ca.pem",
                                "cert": None,
                                "key": None,
                            },
                            "isolation_level": "read committed",
                        },
                    },
                },
                id="mariadb-overrides",
            ),
            pytest.param(
                {
                    "PAPERLESS_DBENGINE": "mariadb",
                    "PAPERLESS_DBHOST": "mariahost",
                    "PAPERLESS_DBSSLMODE": "REQUIRED",
                    "PAPERLESS_DBSSLROOTCERT": "/certs/ca.pem",
                    "PAPERLESS_DBSSLCERT": "/certs/client.pem",
                    "PAPERLESS_DBSSLKEY": "/certs/client.key",
                    "PAPERLESS_DB_TIMEOUT": "25",
                },
                {
                    "default": {
                        "ENGINE": "django.db.backends.mysql",
                        "HOST": "mariahost",
                        "NAME": "paperless",
                        "USER": "paperless",
                        "PASSWORD": "paperless",
                        "OPTIONS": {
                            "read_default_file": "/etc/mysql/my.cnf",
                            "charset": "utf8mb4",
                            "collation": "utf8mb4_unicode_ci",
                            "ssl_mode": "REQUIRED",
                            "ssl": {
                                "ca": "/certs/ca.pem",
                                "cert": "/certs/client.pem",
                                "key": "/certs/client.key",
                            },
                            "connect_timeout": 25,
                            "isolation_level": "read committed",
                        },
                    },
                },
                id="mariadb-legacy-ssl-and-timeout",
            ),
        ],
    )
    def test_parse_db_settings(
        self,
        tmp_path: Path,
        mocker: MockerFixture,
        env_vars: dict[str, str],
        expected_database_settings: dict[str, dict],
    ) -> None:
        """Test various database configurations with defaults and overrides."""
        mocker.patch.dict(os.environ, env_vars, clear=True)

        if (
            "default" in expected_database_settings
            and expected_database_settings["default"]["NAME"] is None
        ):
            expected_database_settings["default"]["NAME"] = str(
                tmp_path / "db.sqlite3",
            )

        settings = parse_db_settings(tmp_path)

        assert settings == expected_database_settings
