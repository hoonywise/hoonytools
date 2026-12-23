"""
Unified session management for HoonyTools.

Handles credentials, connections, and cleanup for dual schema support (schema1/schema2).
This module merges the previous session.py and dwh_session.py into a single unified system.
"""
import configparser
import contextlib
import locale
import logging
import os
import shutil
from configparser import ConfigParser
from dataclasses import dataclass

from libs import password_store
from libs.paths import PROJECT_PATH as BASE_PATH

logger = logging.getLogger(__name__)

CONFIG_PATH = BASE_PATH / "libs" / "config.ini"

# =============================================================================
# Unified Schema Storage
# =============================================================================

schemas = {
    'schema1': {
        'credentials': None,  # {'user': ..., 'password': ..., 'dsn': ..., 'save': bool}
        'label': 'Not Connected',
    },
    'schema2': {
        'credentials': None,
        'label': 'Not Connected',
    }
}

# Last-used credentials for backward compatibility (may be removed in future)
stored_credentials = None


# =============================================================================
# Label Management
# =============================================================================

def get_label(schema):
    """Get display label for a schema pane.
    
    Args:
        schema: 'schema1' or 'schema2'
    
    Returns:
        The label string (username if connected, 'Not Connected' otherwise)
    """
    return schemas.get(schema, {}).get('label', 'Not Connected')


def set_label(schema, label):
    """Set display label for a schema pane.
    
    Args:
        schema: 'schema1' or 'schema2'
        label: The label to display (typically the username)
    """
    if schema in schemas:
        schemas[schema]['label'] = label


# =============================================================================
# Credential Management
# =============================================================================

def get_credentials(schema):
    """Get credentials for a schema.
    
    Args:
        schema: 'schema1' or 'schema2'
    
    Returns:
        Credentials dict or None if not set
    """
    return schemas.get(schema, {}).get('credentials')


def set_credentials(schema, credentials):
    """Set credentials for a schema.
    
    Args:
        schema: 'schema1' or 'schema2'
        credentials: Dict with 'user', 'password', 'dsn', optionally 'save'
    """
    global stored_credentials
    if schema in schemas:
        schemas[schema]['credentials'] = credentials
        # Update label to username when credentials are set
        if credentials and credentials.get('user'):
            schemas[schema]['label'] = credentials['user']
            # Update the GUI label widget if registered
            update_label_widget(schema)
        # Also update stored_credentials for backward compatibility
        stored_credentials = credentials


def clear_credentials(schema):
    """Clear credentials for a schema.
    
    Args:
        schema: 'schema1' or 'schema2'
    """
    if schema in schemas:
        schemas[schema]['credentials'] = None
        schemas[schema]['label'] = 'Not Connected'


# =============================================================================
# Connection Management
# =============================================================================

def register_connection(root, conn, schema):
    """Register a connection object on a window/root for centralized cleanup.
    
    The connection will be closed when cleanup(root, schema) is called.
    
    Args:
        root: The Tkinter root/window to attach the connection to
        conn: The database connection object
        schema: 'schema1' or 'schema2'
    """
    try:
        if root is None or conn is None:
            return
        
        # Get or create the unified connection dict
        db_conns = getattr(root, '_db_conns', None)
        if db_conns is None:
            db_conns = {'schema1': [], 'schema2': []}
            setattr(root, '_db_conns', db_conns)
        
        # Ensure schema key exists
        if schema not in db_conns:
            db_conns[schema] = []
        
        # Avoid duplicate registrations
        if conn not in db_conns[schema]:
            db_conns[schema].append(conn)
            logger.debug(f"Registered connection for {schema} on root={root}")
    except Exception:
        logger.exception(f'Error registering {schema} connection')


def unregister_connection(root, conn, schema):
    """Remove a previously registered connection from the window's registry.
    
    Args:
        root: The Tkinter root/window
        conn: The database connection object to remove
        schema: 'schema1' or 'schema2'
    """
    try:
        if root is None or conn is None:
            return
        
        db_conns = getattr(root, '_db_conns', None)
        if db_conns and schema in db_conns:
            try:
                db_conns[schema].remove(conn)
            except ValueError:
                pass  # Connection not in list
    except Exception:
        logger.exception(f'Error unregistering {schema} connection')


def close_connections(root=None, schema=None):
    """Close registered connections.
    
    Args:
        root: The Tkinter root/window. If None, does nothing.
        schema: 'schema1', 'schema2', or None to close all schemas
    """
    try:
        if root is None:
            return
        
        db_conns = getattr(root, '_db_conns', None)
        if not db_conns:
            return
        
        # Determine which schemas to close
        schemas_to_close = [schema] if schema else ['schema1', 'schema2']
        
        for s in schemas_to_close:
            conns = db_conns.get(s, [])
            logger.debug(f"Closing {len(conns)} connections for {s}")
            for c in conns:
                if c:
                    try:
                        c.close()
                    except Exception:
                        logger.debug(f"Failed closing {s} connection", exc_info=True)
            # Clear the list
            db_conns[s] = []
        
        # Remove the attribute entirely if both are empty
        if not db_conns.get('schema1') and not db_conns.get('schema2'):
            try:
                delattr(root, '_db_conns')
            except Exception:
                pass
    except Exception:
        logger.exception("Error while closing connections")


def clear_unsaved_credentials(schema=None):
    """Clear in-memory credentials when they weren't saved to config.ini.
    
    Args:
        schema: 'schema1', 'schema2', or None to check all schemas
    """
    global stored_credentials
    try:
        cfg = ConfigParser()
        cfg.read(CONFIG_PATH)
        
        schemas_to_check = [schema] if schema else ['schema1', 'schema2']
        
        for s in schemas_to_check:
            if not cfg.has_section(s):
                if s in schemas:
                    schemas[s]['credentials'] = None
                    schemas[s]['label'] = 'Not Connected'
                    logger.debug(f"Cleared in-memory {s} credentials (not saved to config.ini)")
        
        # Clear stored_credentials if no credentials remain
        if not schemas['schema1']['credentials'] and not schemas['schema2']['credentials']:
            stored_credentials = None
    except _CONFIG_ERRORS as e:
        logger.error(f"Failed to clear unsaved credentials ({type(e).__name__})")


def cleanup(root=None, schema=None):
    """Perform full session cleanup for the given window/root.
    
    Args:
        root: The Tkinter root/window
        schema: 'schema1', 'schema2', or None to clean all
    """
    close_connections(root, schema)
    clear_unsaved_credentials(schema)


# =============================================================================
# Saved Logins
#
# config.ini holds the username, the DSN and a marker. The password is in the
# credential store of the operating system (libs/password_store.py).
# =============================================================================

MARKER_OPTION = "password_saved"
MARKER_VALUE = "credential store"

# What opening or parsing config.ini can raise (a wrong encoding is a ValueError).
# Show and log only the kind: the text of a parsing error quotes lines of the file.
_CONFIG_ERRORS = (OSError, ValueError, configparser.Error)


@dataclass(frozen=True)
class SavedLogin:
    """A login as it is saved for a schema."""

    user: str
    dsn: str
    password: str  # empty if there is none, or if it cannot be read
    in_store: bool  # the password belongs in the credential store
    problem: str | None  # why the password cannot be read


def load_config() -> ConfigParser:
    """Read config.ini. A missing file is empty, any other failure raises.

    ConfigParser.read() would skip a file that it cannot open, and the next
    write would then replace the whole file.
    """
    cfg = ConfigParser()
    try:
        data = CONFIG_PATH.read_bytes()
    except FileNotFoundError:
        return cfg
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = data.decode(locale.getencoding())
    cfg.read_string(text)
    return cfg


def _write_config(cfg: ConfigParser) -> None:
    """Write config.ini. Raises OSError, and then the old file is still complete."""
    path = CONFIG_PATH.resolve()  # a link stays a link
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.exists()
    if exists and not os.access(path, os.W_OK):
        raise PermissionError(f"{path.name} is read-only")

    # Private until it has the rights of the old file: that one can hold a password
    mode = 0o600 if exists else 0o666
    new_file = path.with_name(f"config.ini.{os.getpid()}.tmp")
    try:
        with open(new_file, 'w', encoding='utf-8', opener=lambda name, flags: os.open(name, flags, mode)) as f:
            cfg.write(f)
        if exists:
            # Some network drives have no such rights
            if hasattr(os, 'chown'):
                with contextlib.suppress(OSError):
                    os.chown(new_file, -1, path.stat().st_gid)
            with contextlib.suppress(OSError):
                shutil.copymode(path, new_file)
        os.replace(new_file, path)
    finally:
        new_file.unlink(missing_ok=True)


def _get(cfg: ConfigParser, schema: str, option: str) -> str:
    """Return an option of a schema's section, or an empty text."""
    try:
        value = cfg.get(schema, option, fallback='')
    except configparser.InterpolationError:
        # A single % that someone typed into the file
        value = cfg.get(schema, option, raw=True, fallback='')
    return value.strip()


def _set_login(cfg: ConfigParser, schema: str, user: str, dsn: str, in_store: bool) -> None:
    """Fill the section of a schema. A password is never written."""
    cfg.remove_section(schema)
    cfg.add_section(schema)
    cfg.set(schema, 'user', user.replace('%', '%%'))
    cfg.set(schema, 'dsn', dsn.replace('%', '%%'))
    if in_store:
        cfg.set(schema, MARKER_OPTION, MARKER_VALUE)


def _drop_unused_entry(cfg: ConfigParser, user: str, dsn: str) -> str | None:
    """Delete the entry of a login from the store, unless a schema still uses it.

    Returns:
        None, or why the entry could not be deleted
    """
    in_use = {
        password_store.entry_name(_get(cfg, schema, 'user'), _get(cfg, schema, 'dsn'))
        for schema in schemas
        if cfg.has_option(schema, MARKER_OPTION)
    }
    if password_store.entry_name(user, dsn) in in_use:
        return None
    try:
        password_store.delete_password(user, dsn)
    except password_store.StoreError as e:
        return f"The old password is still in the credential store. {e}"
    return None


def _is_saved(cfg: ConfigParser, schema: str, user: str, password: str, dsn: str) -> bool | None:
    """Tell whether exactly this login is already saved, in config.ini or in the store.

    Returns:
        True or False, or None if the store does not tell
    """
    name = password_store.entry_name(user, dsn)
    if password_store.entry_name(_get(cfg, schema, 'user'), _get(cfg, schema, 'dsn')) != name:
        return False
    in_file = _get(cfg, schema, 'password')
    if in_file or not cfg.has_option(schema, MARKER_OPTION):
        return in_file == password
    try:
        return password_store.get_password(user, dsn) == password
    except password_store.StoreError:
        return None


def _store_login(schema: str, user: str, password: str, dsn: str) -> ConfigParser:
    """Put a password in the store and the marker in config.ini, or change nothing.

    Returns:
        config.ini as it is now

    Raises:
        StoreError, or one of _CONFIG_ERRORS
    """
    before = password_store.get_password(user, dsn)
    password_store.set_password(user, dsn, password)
    try:
        # Read it now, not earlier: the store may have waited for an answer, and
        # another copy of the app may have saved something in the meantime
        cfg = load_config()
        old_section = cfg.items(schema, raw=True) if cfg.has_section(schema) else None
        _set_login(cfg, schema, user, dsn, in_store=True)
        if cfg.items(schema, raw=True) != old_section:
            _write_config(cfg)
    except _CONFIG_ERRORS:
        with contextlib.suppress(password_store.StoreError):
            if before is None:
                password_store.delete_password(user, dsn)
            else:
                password_store.set_password(user, dsn, before)
        raise
    return cfg


def read_login(schema: str) -> SavedLogin | None:
    """Read the saved login of a schema. Never writes.

    Args:
        schema: 'schema1' or 'schema2'

    Returns:
        The login, or None if nothing is saved or config.ini cannot be read
    """
    try:
        cfg = load_config()
    except _CONFIG_ERRORS as e:
        logger.debug(f"config.ini cannot be read ({type(e).__name__})")
        return None
    if not cfg.has_section(schema):
        return None

    user, dsn = _get(cfg, schema, 'user'), _get(cfg, schema, 'dsn')
    password = _get(cfg, schema, 'password')
    if password or not cfg.has_option(schema, MARKER_OPTION):
        return SavedLogin(user, dsn, password, False, None)

    try:
        stored = password_store.get_password(user, dsn)
    except password_store.StoreError as e:
        return SavedLogin(user, dsn, '', True, str(e))
    if not stored:
        return SavedLogin(user, dsn, '', True, "The credential store has no password for this login.")
    return SavedLogin(user, dsn, stored, True, None)


def save_login(schema: str, user: str, password: str, dsn: str) -> str | None:
    """Save a login: the password in the credential store, the rest in config.ini.

    If the store fails, the password is not saved anywhere. If the file fails, the
    store is as it was before.

    Args:
        schema: 'schema1' or 'schema2'

    Returns:
        None if the login is saved, else the problem in a sentence for the user
    """
    try:
        cfg = load_config()
    except _CONFIG_ERRORS as e:
        return f"config.ini cannot be read ({type(e).__name__})."
    old = (_get(cfg, schema, 'user'), _get(cfg, schema, 'dsn'))
    old_in_store = cfg.has_option(schema, MARKER_OPTION)

    problem = None
    try:
        cfg = _store_login(schema, user, password, dsn)
    except _CONFIG_ERRORS as e:
        return f"config.ini cannot be changed ({type(e).__name__})."
    except password_store.StoreError as e:
        problem = str(e)
        saved = _is_saved(cfg, schema, user, password, dsn)
        if saved:
            return None
        if saved is None:
            return f"{problem} The password that was saved before stays as it is."
        # What is saved is outdated now, and must not be used at the next start
        _set_login(cfg, schema, user, dsn, in_store=False)
        try:
            _write_config(cfg)
        except OSError:
            return problem

    if old_in_store:
        left_over = _drop_unused_entry(cfg, *old)
        if left_over:
            logger.warning(left_over)
    return problem


def forget_login(schema: str) -> str | None:
    """Remove the saved login of a schema, and its password from the store.

    Args:
        schema: 'schema1' or 'schema2'

    Returns:
        None if everything is removed, else the problem in a sentence for the user
    """
    try:
        cfg = load_config()
    except _CONFIG_ERRORS as e:
        return f"config.ini cannot be read ({type(e).__name__})."
    old = (_get(cfg, schema, 'user'), _get(cfg, schema, 'dsn'))
    old_in_store = cfg.has_option(schema, MARKER_OPTION)

    if not cfg.remove_section(schema):
        return None
    try:
        _write_config(cfg)
    except OSError as e:
        return f"config.ini cannot be written ({type(e).__name__})."
    return _drop_unused_entry(cfg, *old) if old_in_store else None


def _move_password(schema: str, login: SavedLogin) -> str:
    """Move a password from config.ini to the store. If that fails, the file stays as it is.

    Returns:
        What happened, for the log pane
    """
    try:
        # Next to the marker, the password in the file was typed later and is the right
        # one. Without it, the entry is from another copy of the app and may be newer.
        if not load_config().has_option(schema, MARKER_OPTION):
            in_store = password_store.get_password(login.user, login.dsn)
            if in_store and in_store != login.password:
                return (
                    "The saved password stays in config.ini. The credential store has a different one for "
                    "this login. Enter the right one in Settings, Connections, and click OK.")
        _store_login(schema, login.user, login.password, login.dsn)
    except password_store.StoreError as e:
        return f"The saved password stays in config.ini. {e}"
    except _CONFIG_ERRORS as e:
        return f"The saved password stays in config.ini, which cannot be changed ({type(e).__name__})."
    return "The saved password was moved from config.ini to the credential store."


def load_saved_credentials() -> list[str]:
    """Load the saved logins on startup, and move passwords out of config.ini.

    Populates schemas dict with every login whose password is known.

    Returns:
        Lines for the log pane, which does not exist yet at this point
    """
    global stored_credentials
    try:
        load_config()
    except _CONFIG_ERRORS as e:
        return [f"The saved logins were not loaded: config.ini cannot be read ({type(e).__name__})."]

    notices = []
    logins = {schema: read_login(schema) for schema in ('schema1', 'schema2')}
    # Both schemas can use one login, which has one entry. If the passwords differ,
    # nobody but the user knows which one is right.
    passwords = {}
    for login in logins.values():
        if login and login.password:
            passwords.setdefault(password_store.entry_name(login.user, login.dsn), set()).add(login.password)

    for schema, login in logins.items():
        title = 'Schema 1' if schema == 'schema1' else 'Schema 2'
        if login is None:
            continue
        if login.problem:
            notices.append(f"{title}: You will be asked for the password. {login.problem}")
        if not (login.user and login.dsn and login.password):
            continue
        if not login.in_store:
            if len(passwords[password_store.entry_name(login.user, login.dsn)]) > 1:
                notices.append(
                    f"{title}: The saved password stays in config.ini. The other schema has a different password "
                    f"for the same login. Enter the right one for both in Settings.")
            else:
                notices.append(f"{title}: {_move_password(schema, login)}")

        creds = {'user': login.user, 'password': login.password, 'dsn': login.dsn, 'save': True}
        schemas[schema]['credentials'] = creds
        schemas[schema]['label'] = login.user
        stored_credentials = creds  # Last loaded becomes stored
        logger.debug(f"Loaded the saved login for {schema}: {login.user}")
    return notices


# =============================================================================
# Pane Label Widget Management (for GUI updates)
# =============================================================================

# References to label widgets for dynamic updates
_label_widgets = {
    'schema1': None,
    'schema2': None
}


def register_label_widget(schema, widget):
    """Register a label widget for a schema pane.
    
    Args:
        schema: 'schema1' or 'schema2'
        widget: The Tkinter Label widget to update
    """
    _label_widgets[schema] = widget


def update_label_widget(schema):
    """Update the label widget for a schema pane with current label value.
    
    Args:
        schema: 'schema1' or 'schema2'
    """
    widget = _label_widgets.get(schema)
    if widget:
        try:
            label = get_label(schema)
            widget.config(text=label)
        except Exception:
            logger.debug(f"Failed to update label widget for {schema}", exc_info=True)
