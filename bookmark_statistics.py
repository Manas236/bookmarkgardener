class Bookmark:
    def __init__(self,
                 url: str,
                 title: str,
                 original_add_date: int,
                 last_modified: Optional[int] = None,
                 icon: Optional[str] = None,
                 status_code: Optional[int] = None,
                 error_message: Optional[str] = None,
                 parent_folder: Optional[str] = None,
                 is_duplicate: bool = False,
                 original_line_number: Optional[int] = None):
        self.url = url
        self.title = title
        self.original_add_date = original_add_date
        self.last_modified = last_modified
        self.icon = icon
        self.status_code = status_code
        self.error_message = error_message
        self.parent_folder = parent_folder
        self.is_duplicate = is_duplicate
        self.original_line_number = original_line_number

class Folder:
    def __init__(self,
                 name: str,
                 original_add_date: int,
                 children: Optional[List[Union[Bookmark, 'Folder']]] = None): # 'Folder' for forward reference in type hint
        self.name = name
        self.original_add_date = original_add_date
        self.children = children if children is not None else []

import html
import time
import os
from typing import List, Union, Optional
import csv
import io
import datetime

def _escape_html_attr(text: str) -> str:
    """Escapes text for use in HTML attributes."""
    return html.escape(text, quote=True)

def _escape_html_text(text: str) -> str:
    """Escapes text for use in HTML body/content."""
    return html.escape(text, quote=False)

def _generate_dt_content_recursive(items: List[Union[Bookmark, Folder]], indent_level: int) -> str:
    """
    Recursively generates the <DT> elements for bookmarks and folders within a <DL><p>...</p></DL> block.

    Args:
        items: A list of Bookmark and Folder objects to process.
        indent_level: The current indentation level for pretty-printing the HTML.

    Returns:
        A string containing the HTML <DT> elements and their nested <DL> structures.
    """
    html_parts = []
    # <DT> elements are children of <DL><p>, so they are indented one level deeper than the <DL> itself.
    indent_str_dt = "    " * (indent_level + 1)
    # A folder's <DL> and its inner <p> are indented two levels deeper than the parent <DL>.
    indent_str_dl_p = "    " * (indent_level + 2)

    for item in items:
        if isinstance(item, Bookmark):
            add_date_str = str(item.original_add_date) # Unix timestamp
            
            # Collect optional attributes for the <A> tag
            other_attrs = []
            if item.last_modified is not None:
                other_attrs.append(f"LAST_MODIFIED=\"{item.last_modified}\"")
            if item.icon is not None:
                other_attrs.append(f"ICON=\"{_escape_html_attr(item.icon)}\"")
            
            attrs_str = " ".join(other_attrs)
            if attrs_str:
                attrs_str = " " + attrs_str # Add a leading space if attributes exist

            html_parts.append(
                f"{indent_str_dt}<DT><A HREF=\"{_escape_html_attr(item.url)}\" ADD_DATE=\"{add_date_str}\"{attrs_str}>"
                f"{_escape_html_text(item.title)}</A>"
            )
        elif isinstance(item, Folder):
            add_date_str = str(item.original_add_date) # Unix timestamp
            
            # Recursively generate content for the folder's children.
            # This content will be nested within the folder's own <DL><p>...</p></DL> block.
            children_dt_content = _generate_dt_content_recursive(item.children, indent_level + 2)

            html_parts.append(
                f"{indent_str_dt}<DT><H3 ADD_DATE=\"{add_date_str}\">"
                f"{_escape_html_text(item.name)}</H3>"
            )
            # A folder's children are wrapped in a <DL><p>...</p></DL> block.
            html_parts.append(f"{indent_str_dl_p}<DL><p>")
            html_parts.append(children_dt_content)
            html_parts.append(f"{indent_str_dl_p}</p></DL>")
    
    return "\n".join(html_parts)

def generate_html_output(processed_data: List[Union[Bookmark, Folder]], output_file_path: str):
    """
    Generates a cleaned HTML bookmark file from the processed bookmark data.
    The output mimics the standard browser bookmark export format.

    Args:
        processed_data: A list of Bookmark and Folder objects, representing the
                        root level of the bookmark hierarchy.
        output_file_path: The path to save the generated HTML file.
    """
    # Start the root DL content generation. The root <DL><p> is at indent level 0.
    root_dt_content = _generate_dt_content_recursive(processed_data, 0)

    # Standard HTML bookmark file header/footer.
    # A common practice is to use the current timestamp for the overall file header.
    current_timestamp = int(time.time())

    html_template = f"""<!DOCTYPE NETSCAPE-Bookmark-file-1>
<!-- This is an automatically generated file.
     It will be read and overwritten.
     DO NOT EDIT! -->
<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">
<TITLE>Bookmarks</TITLE>
<H1 ADD_DATE="{current_timestamp}">Bookmarks</H1>
<DL><p>
{root_dt_content}
</p></DL>"""

    try:
        with open(output_file_path, 'w', encoding='utf-8') as f:
            f.write(html_template)
    except IOError as e:
        # For a command-line utility, printing to stderr is a common way to report errors.
        # This can be caught by calling scripts or users.
        print(f"Error writing HTML file '{output_file_path}': {e}", file=os.sys.stderr)
    except Exception as e:
        print(f"An unexpected error occurred while writing HTML file '{output_file_path}': {e}", file=os.sys.stderr)


def generate_csv_report(bookmarks: List[Bookmark], output_file_path: str):
    """
    Generates a structured CSV report from a flat list of Bookmark objects.
    This report provides details on each bookmark, including its status and duplication.

    Args:
        bookmarks: A flat list of Bookmark objects to report on.
        output_file_path: The path to save the generated CSV file.
    """
    # Define CSV headers. The order specified here will be the order in the CSV file.
    fieldnames = [
        "URL",
        "Title",
        "Parent Folder Path",
        "Original Add Date (Timestamp)",
        "Original Add Date (UTC)",
        "Status Code",
        "Status Description",
        "Is Broken",
        "Is Duplicate",
        "Original Line Number",
        "Last Modified (Timestamp)",
        "Icon URI"
    ]

    # Use StringIO to build the CSV content in memory first.
    # This is efficient for smaller files and allows for error handling before writing.
    output_buffer = io.StringIO()
    # csv.DictWriter maps dictionaries to rows using the fieldnames.
    # lineterminator='\n' ensures consistent line endings across platforms.
    writer = csv.DictWriter(output_buffer, fieldnames=fieldnames, lineterminator='\n')

    writer.writeheader() # Write the header row.

    for bookmark in bookmarks:
        # Determine status description and if the link is considered broken.
        status_description = "N/A (Not Checked)"
        is_broken = False
        if bookmark.status_code is not None:
            if 200 <= bookmark.status_code < 300:
                status_description = "OK"
            elif 300 <= bookmark.status_code < 400:
                status_description = "Redirect"
            elif bookmark.status_code >= 400:
                status_description = "Broken (Client/Server Error)"
                is_broken = True
            else: # Other status codes like 1xx (informational)
                status_description = f"Unknown Status ({bookmark.status_code})"
        
        if bookmark.error_message:
            # If an error message exists, it overrides/supplements the status code.
            # An error message typically implies the link is unreachable or problematic.
            status_description = f"Error: {bookmark.error_message}"
            is_broken = True
            # If status_code was not None and indicated broken, we might combine:
            if bookmark.status_code and 400 <= bookmark.status_code:
                 status_description = f"Status {bookmark.status_code} - {bookmark.error_message}"
            elif bookmark.status_code and 100 <= bookmark.status_code < 400:
                 status_description = f"Status {bookmark.status_code} (Redirect/OK) but {bookmark.error_message}"


        # Convert Unix timestamp to a human-readable UTC date string.
        original_add_date_utc = ""
        if bookmark.original_add_date is not None:
            try:
                original_add_date_utc = datetime.datetime.fromtimestamp(
                    bookmark.original_add_date, tz=datetime.timezone.utc
                ).strftime('%Y-%m-%d %H:%M:%S UTC')
            except (ValueError, TypeError):
                # Handle cases where timestamp might be invalid
                original_add_date_utc = "Invalid Timestamp"

        # Prepare data for the current row.
        # Provide default empty strings for None values to keep CSV clean.
        row_data = {
            "URL": bookmark.url,
            "Title": bookmark.title,
            # If parent_folder is None or empty, default to '/' for root.
            "Parent Folder Path": bookmark.parent_folder if bookmark.parent_folder else "/",
            "Original Add Date (Timestamp)": bookmark.original_add_date if bookmark.original_add_date is not None else "",
            "Original Add Date (UTC)": original_add_date_utc,
            "Status Code": bookmark.status_code if bookmark.status_code is not None else "",
            "Status Description": status_description,
            "Is Broken": is_broken,
            "Is Duplicate": bookmark.is_duplicate,
            "Original Line Number": bookmark.original_line_number if bookmark.original_line_number is not None else "",
            "Last Modified (Timestamp)": bookmark.last_modified if bookmark.last_modified is not None else "",
            "Icon URI": bookmark.icon if bookmark.icon is not None else ""
        }
        writer.writerow(row_data)

    try:
        # Write the buffered CSV content to the specified file.
        with open(output_file_path, 'w', encoding='utf-8', newline='') as f:
            f.write(output_buffer.getvalue())
    except IOError as e:
        print(f"Error writing CSV file '{output_file_path}': {e}", file=os.sys.stderr)
    except Exception as e:
        print(f"An unexpected error occurred while writing CSV file '{output_file_path}': {e}", file=os.sys.stderr)