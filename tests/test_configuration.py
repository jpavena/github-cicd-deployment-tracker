"""Configuration failures must preserve files and keep secrets out of errors."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from app.configuration import ConfigurationError, read_settings, save_settings
from app.webhook_config import load_webhook_settings, validate_relay_url
from app.webhook_proxy import main as gateway_main
from scripts import configure_webex, sync_webhook


class SettingsTestCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'settings.json'


class ConfigurationTests(SettingsTestCase):
    def test_missing_invalid_utf8_and_non_object_files_have_safe_errors(self):
        with self.assertRaises(ConfigurationError):
            read_settings(self.path)
        for content in (b'\xffprivate-secret', b'{private-secret', b'[]'):
            self.path.write_bytes(content)
            with self.subTest(content=content), self.assertRaises(ConfigurationError) as error:
                read_settings(self.path)
            self.assertNotIn('private-secret', str(error.exception))

    def test_utf8_bom_is_accepted_for_windows_generated_settings(self):
        self.path.write_text('{"value": 1}', encoding='utf-8-sig')
        self.assertEqual(read_settings(self.path), {'value': 1})

    def test_successful_save_replaces_complete_configuration(self):
        self.path.write_text('{"old": true}')
        save_settings(self.path, {'new': True})
        self.assertEqual(read_settings(self.path), {'new': True})
        self.assertEqual(list(self.path.parent.glob('.config-*')), [])

    def test_failed_replace_preserves_previous_file_and_cleans_temporary_secret(self):
        self.path.write_text('{"old": true}')
        with patch('app.configuration.Path.replace', side_effect=PermissionError('private-secret')):
            with self.assertRaises(ConfigurationError) as error:
                save_settings(self.path, {'token': 'private-secret'})
        self.assertNotIn('private-secret', str(error.exception))
        self.assertEqual(read_settings(self.path), {'old': True})
        self.assertEqual(list(self.path.parent.glob('.config-*')), [])


class WebhookConfigurationTests(SettingsTestCase):
    def valid(self):
        return {'repository': 'owner/repo', 'branch': 'feature/demo', 'secret': 's' * 32,
                'relay_url': 'https://smee.io/Example123', 'hook_id': 123}

    def test_valid_config_preserves_hook_identity(self):
        save_settings(self.path, self.valid())
        self.assertEqual(load_webhook_settings(self.path), self.valid())

    def test_bad_fields_are_rejected_without_exposing_values(self):
        cases = {'repository': [None, 'private-secret', 12],
                 'branch': [None, '../private-secret', 'a..b', 'a//b', 'a.lock/b', '-branch'],
                 'secret': [None, 'private-secret', 's' * 31, 's' * 32 + '\n'],
                 'hook_id': [True, -1, 'private-secret']}
        for key, values in cases.items():
            for value in values:
                config = self.valid()
                config[key] = value
                save_settings(self.path, config)
                with self.subTest(key=key, value=value), self.assertRaises(ConfigurationError) as error:
                    load_webhook_settings(self.path)
                self.assertNotIn('private-secret', str(error.exception))

    def test_invalid_relay_destinations_are_rejected(self):
        for url in ('http://smee.io/a', 'https://other.test/a', 'https://smee.io:444/a',
                    'https://user:private-secret@smee.io/a', 'https://smee.io/a?x=1',
                    'https://smee.io/a#x', 'https://[bad', 123, ''):
            with self.subTest(url=url), self.assertRaises(ConfigurationError):
                validate_relay_url(url)

    def test_gateway_invalid_config_does_not_bind_a_socket(self):
        output = io.StringIO()
        with patch('app.webhook_proxy.WebhookServer') as server, redirect_stderr(output):
            self.assertEqual(gateway_main(['--config', str(self.path)]), 1)
        server.assert_not_called()
        self.assertNotIn('Traceback', output.getvalue())

    def test_sync_updates_existing_hook_with_secret_only_in_stdin(self):
        save_settings(self.path, self.valid())
        with patch('scripts.sync_webhook.subprocess.run') as run, redirect_stdout(io.StringIO()):
            run.return_value.returncode = 0
            run.return_value.stdout = '{"id":123}'
            sync_webhook.sync(self.path)
        args, kwargs = run.call_args
        self.assertIn('PATCH', args[0])
        self.assertNotIn('s' * 32, ' '.join(args[0]))
        self.assertEqual(json.loads(kwargs['input'])['config']['secret'], 's' * 32)
        self.assertEqual(kwargs['timeout'], 30)
        self.assertEqual(read_settings(self.path)['hook_id'], 123)

    def test_deleted_hook_is_recreated_and_new_id_saved(self):
        save_settings(self.path, self.valid())
        missing = subprocess.CompletedProcess([], 1, stdout='', stderr='gh: Not Found (HTTP 404)')
        created = subprocess.CompletedProcess([], 0, stdout='{"id":456}', stderr='')
        with patch('scripts.sync_webhook.subprocess.run', side_effect=[missing, created]) as run, \
             redirect_stdout(io.StringIO()):
            sync_webhook.sync(self.path)
        (patch_args, _), (post_args, post_kwargs) = run.call_args_list
        self.assertEqual(patch_args[0][2:5], ['repos/owner/repo/hooks/123', '--method', 'PATCH'])
        self.assertEqual(post_args[0][2:5], ['repos/owner/repo/hooks', '--method', 'POST'])
        self.assertEqual(json.loads(post_kwargs['input'])['name'], 'web')
        self.assertEqual(read_settings(self.path)['hook_id'], 456)

    def test_other_gh_failures_are_not_treated_as_deleted_hooks(self):
        save_settings(self.path, self.valid())
        denied = subprocess.CompletedProcess([], 1, stdout='', stderr='gh: Forbidden (HTTP 403)')
        with patch('scripts.sync_webhook.subprocess.run', return_value=denied) as run:
            with self.assertRaises(ConfigurationError):
                sync_webhook.sync(self.path)
        run.assert_called_once()
        self.assertEqual(read_settings(self.path)['hook_id'], 123)

    def test_new_configuration_creates_hook(self):
        config = self.valid()
        del config['hook_id']
        save_settings(self.path, config)
        with patch('scripts.sync_webhook.subprocess.run') as run, redirect_stdout(io.StringIO()):
            run.return_value = subprocess.CompletedProcess([], 0, stdout='{"id":789}', stderr='')
            sync_webhook.sync(self.path)
        self.assertIn('POST', run.call_args.args[0])
        self.assertEqual(read_settings(self.path)['hook_id'], 789)

    def test_bad_gh_response_does_not_replace_existing_hook_id(self):
        for response in ('private-secret', '{}', '[]', '{"id":true}'):
            save_settings(self.path, self.valid())
            with patch('scripts.sync_webhook.subprocess.run') as run:
                run.return_value.returncode = 0
                run.return_value.stdout = response
                with self.assertRaises(ConfigurationError) as error:
                    sync_webhook.sync(self.path)
            self.assertNotIn('private-secret', str(error.exception))
            self.assertEqual(read_settings(self.path)['hook_id'], 123)


class SetupCliTests(unittest.TestCase):
    def test_setup_disk_error_is_reported_without_traceback_or_secret(self):
        output = io.StringIO()
        with patch('scripts.configure_webex.getpass.getpass', return_value='private-secret'), \
             patch('builtins.input', side_effect=['1', 'y']), \
             patch('scripts.configure_webex.WebexClient') as client, \
             patch('scripts.configure_webex.save_settings', side_effect=ConfigurationError('Cannot save configuration.')), \
             redirect_stderr(output), redirect_stdout(io.StringIO()):
            client.return_value.list_rooms.return_value = [{'id': 'room', 'title': 'Project'}]
            self.assertEqual(configure_webex.main(), 1)
        self.assertIn('Cannot save', output.getvalue())
        self.assertNotIn('private-secret', output.getvalue())

    def test_sync_service_errors_are_sanitized_and_not_retried(self):
        for error in (FileNotFoundError('private-secret'), subprocess.TimeoutExpired('gh private-secret', 30)):
            output = io.StringIO()
            with patch('scripts.sync_webhook.sync', side_effect=error) as sync, redirect_stderr(output):
                self.assertEqual(sync_webhook.main([]), 1)
            sync.assert_called_once()
            self.assertNotIn('private-secret', output.getvalue())
