import os
from datetime import datetime
from typing import List, Optional
from dataclasses import dataclass # Using dataclasses for a simple data structure, as it's a built-in module

from bs4 import BeautifulSoup


# Define BookmarkEntry directly in this file, replacing the external dependency.
@dataclass
class BookmarkEntry:
    """
    Represents a single bookmark entry parsed from an HTML file.
    """
    url: str
    title: str
    add_date: Optional[datetime] = None
    last_modified: Optional[datetime] = None


def parse_bookmark_html(html_file_path: str) -> List[BookmarkEntry]:
    """
    Parses an exported browser bookmark HTML file, extracting URL and title
    information along with creation and modification dates if available.

    This function is designed to handle standard Netscape-style bookmark HTML
    exports, commonly used by browsers like Chrome, Firefox, and Edge.

    Args:
        html_file_path: The path to the HTML file containing the bookmarks.

    Returns:
        A list of BookmarkEntry objects, each representing a parsed bookmark.
        Returns an empty list if the file cannot be found, read, or contains
        no valid bookmark entries.
    """
    if not os.path.exists(html_file_path):
        print(f"Error: HTML file not found at '{html_file_path}'")
        return []

    bookmark_entries: List[BookmarkEntry] = []
    html_content: str

    try:
        # Attempt to read the file with UTF-8, which is the most common encoding.
        with open(html_file_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
    except UnicodeDecodeError:
        # If UTF-8 fails, try 'latin-1' as a fallback, common for older or
        # non-standard HTML files, especially from Windows systems.
        print(f"Warning: Could not decode '{html_file_path}' with UTF-8. Trying common alternative 'latin-1'.")
        try:
            with open(html_file_path, 'r', encoding='latin-1') as f:
                html_content = f.read()
        except Exception as e:
            print(f"Error reading HTML file '{html_file_path}' with latin-1: {e}")
            return []
    except Exception as e:
        # Catch any other file reading errors (e.g., permissions).
        print(f"Error reading HTML file '{html_file_path}': {e}")
        return []

    # Initialize BeautifulSoup with the HTML content.
    # 'html.parser' is a built-in Python library parser, aligning with the
    # "common Python libraries" requirement without needing external parsers like lxml.
    soup = BeautifulSoup(html_content, 'html.parser')

    # Bookmark entries are typically represented by <a> (anchor) tags in browser exports.
    for link_tag in soup.find_all('a'):
        url = link_tag.get('href')
        title = link_tag.get_text(strip=True)  # strip=True removes leading/trailing whitespace

        # A valid bookmark entry must have a non-empty URL and a non-empty title.
        if url and title:
            # Browser bookmark exports often include 'add_date' and 'last_modified'
            # attributes. These are usually Unix timestamps (seconds since epoch).
            add_date_str = link_tag.get('add_date')
            last_modified_str = link_tag.get('last_modified')

            add_date: Optional[datetime] = None
            last_modified: Optional[datetime] = None

            try:
                if add_date_str:
                    # Convert Unix timestamp string to datetime object.
                    add_date = datetime.fromtimestamp(int(add_date_str))
                if last_modified_str:
                    # Convert Unix timestamp string to datetime object.
                    last_modified = datetime.fromtimestamp(int(last_modified_str))
            except (ValueError, TypeError) as ve:
                # Log a warning if timestamp parsing fails but continue processing.
                # Invalid timestamps shouldn't prevent the entire bookmark from being added.
                print(f"Warning: Could not parse timestamp for bookmark '{title}' (URL: {url}). Error: {ve}")
                # add_date and last_modified will remain None if parsing failed.

            # Create a BookmarkEntry object and add it to our list.
            bookmark_entry = BookmarkEntry(
                url=url,
                title=title,
                add_date=add_date,
                last_modified=last_modified
            )
            bookmark_entries.append(bookmark_entry)

    return bookmark_entries