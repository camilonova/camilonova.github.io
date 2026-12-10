import importlib.machinery
import importlib.util
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch


loader = importlib.machinery.SourceFileLoader(
    'update_books', str(Path(__file__).resolve().parents[1] / 'update_books')
)
spec = importlib.util.spec_from_loader(loader.name, loader)
script = importlib.util.module_from_spec(spec)
loader.exec_module(script)


class UpdateBooksTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(script.os.environ, HARDCOVER_API_TOKEN='test-token')
        env.start()
        self.addCleanup(env.stop)

    def test_requests_read_shelf_and_maps_books(self):
        row = {'rating': 4.5, 'book': {
            'id': 42, 'slug': 'title', 'title': 'Title', 'image': None,
            'contributions': [{'author': {'name': 'Author'}}],
        }}
        body = json.dumps({'data': {'me': [{'username': 'camilonova', 'user_books': [row]}]}}).encode()
        with patch.object(script.urllib.request, 'urlopen', return_value=io.BytesIO(body)) as fetch:
            books = script.fetch_page(7, 'test-token')
        request = fetch.call_args.args[0]
        self.assertEqual(request.get_header('Authorization'), 'Bearer test-token')
        self.assertEqual(json.loads(request.data)['variables'], {
            'limit': 100, 'offset': 7,
        })
        self.assertEqual(books, [{
            'book_id': '42', 'title': 'Title', 'author_name': 'Author',
            'user_rating': '4.5', 'book_large_image_url': '',
            'notes_url': 'https://hardcover.app/books/title',
        }])

    def test_follows_short_pages_until_empty(self):
        with patch.object(script, 'fetch_page', side_effect=[
            [{'book_id': '1'}], [{'book_id': '2'}], [],
        ]) as fetch:
            self.assertEqual(script.fetch_books(), [{'book_id': '1'}, {'book_id': '2'}])
        self.assertEqual([call.args[0] for call in fetch.call_args_list], [0, 1, 2])

    def test_repeated_page_fails(self):
        with patch.object(script, 'fetch_page', return_value=[{'book_id': '1'}]):
            with self.assertRaisesRegex(ValueError, 'duplicate books'):
                script.fetch_books()

    def test_failures_preserve_existing_books(self):
        failures = [
            urllib.error.HTTPError('https://api.hardcover.app', 404, 'Not Found', {}, None),
            b'<html><body>Sign in</body></html>',
            b'{"errors":[{"message":"permission denied"}],"data":null}',
            b'{"data":{"me":[]}}',
            b'{"data":{"me":[{"username":"camilonova","user_books":[]}]}}',
            b'{"data":{"me":[{"username":"camilonova","user_books":[{"book":{}}]}]}}',
        ]
        self.addCleanup(failures[0].close)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'books.json'
            original = '[{"book_id": "existing"}]\n'
            output.write_text(original)
            for failure in failures:
                with self.subTest(failure=failure):
                    kwargs = ({'side_effect': failure} if isinstance(failure, Exception)
                              else {'return_value': io.BytesIO(failure)})
                    with patch.object(script, 'OUTPUT_PATH', output), patch.object(
                        script.urllib.request, 'urlopen', **kwargs
                    ):
                        with self.assertRaisesRegex(SystemExit, 'Could not update books:'):
                            script.main()
                    self.assertEqual(output.read_text(), original)
                    self.assertFalse(output.with_suffix('.json.tmp').exists())

    def test_later_page_failure_preserves_existing_books(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'books.json'
            output.write_text('[]\n')
            with patch.object(script, 'OUTPUT_PATH', output), patch.object(
                script, 'fetch_page', side_effect=[[{'book_id': '1'}], OSError('connection lost')]
            ):
                with self.assertRaises(SystemExit):
                    script.main()
            self.assertEqual(output.read_text(), '[]\n')

    def test_success_writes_complete_list(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'books.json'
            books = [{'book_id': '1'}, {'book_id': '2'}]
            with patch.object(script, 'OUTPUT_PATH', output), patch.object(
                script, 'fetch_books', return_value=books
            ), patch('builtins.print'):
                script.main()
            self.assertEqual(json.loads(output.read_text()), books)
            self.assertFalse(output.with_suffix('.json.tmp').exists())


if __name__ == '__main__':
    unittest.main()
