# Camilo Nova

This is my personal website at: [https://camilonova.com](https://camilonova.com)

## Running

At the terminal

```bash
python3 -m http.server
```

Then open your browser and go to [http://localhost:8000](http://localhost:8000).

## Books

The site syncs public finished books from [Camilo’s Hardcover read shelf](https://hardcover.app/@camilonova/books/read), newest read first.

Create a read-only personal access token in [Hardcover API settings](https://hardcover.app/account/api) with access to public profiles, public libraries, and book catalog data. Save it as the repository Actions secret `HARDCOVER_API_TOKEN`. The **Update books** workflow runs daily at 12:00 UTC and supports manual runs.

To sync locally, set the same environment variable and run `./update_books`. A successful sync replaces `books.json` with the Hardcover shelf. An error, duplicate book, or empty shelf preserves the existing file.

Run the tests with `python3 -B -m unittest discover -s tests`.
