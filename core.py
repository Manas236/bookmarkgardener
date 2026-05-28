import html.parser
import urllib.request
import urllib.error
import csv
import io
import time
from datetime import datetime

# --- Constants & Configuration ---
DEFAULT_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36 BookmarkGardener/1.0"
NETWORK_TIMEOUT = 10  # seconds
RETRY_ATTEMPTS = 2
RETRY_DELAY = 1  # seconds between retries
LINK_CHECK_INTERVAL = 0.1 # seconds between individual link checks to be polite

# --- Bookmark Class ---
class Bookmark:
    """
    Represents a single bookmark with its URL, title, and validation status.
    """
    def __init__(self, url: str, title: str):
        self.url = url.strip()
        self.title = title.strip()
        self.is_broken = None  # True if broken, False if reachable, None if not checked
        self.status_code = None  # HTTP status code if checked
        self.error_message = None  # Detailed error message if broken or failed to check

    def __hash__(self):
        return hash(self.url)

    def __eq__(self, other):
        if not isinstance(other, Bookmark):
            return NotImplemented
        return self.url == other.url

    def __repr__(self):
        status_str = ""
        if self.is_broken is True:
            status_str = "BROKEN"
        elif self.is_broken is False:
            status_str = "OK"
        else:
            status_str = "NOT_CHECKED"
        
        code_str = f" HTTP {self.status_code}" if self.status_code else ""
        error_str = f" Error: {self.error_message}" if self.error_message else ""
        
        return (f"Bookmark(url='{self.url}', title='{self.title}', "
                f"status='{status_str}{code_str}{error_str}')")

# --- HTML Parser for Bookmarks ---
class BookmarkHTMLParser(html.parser.HTMLParser):
    """
    A custom HTML parser to extract URLs and titles from a browser bookmark HTML file.
    It specifically looks for <a> tags within the HTML structure.
    """
    def __init__(self):
        super().__init__()
        self.bookmarks = []
        self._current_href = None
        self._current_title_parts = []
        self._in_anchor = False

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            attrs_dict = dict(attrs)
            href = attrs_dict.get('href')
            if href:
                self._current_href = href
                self._in_anchor = True
                self._current_title_parts = [] # Reset title parts for new anchor

    def handle_endtag(self, tag):
        if tag == 'a':
            if self._in_anchor and self._current_href:
                # Concatenate title parts and strip whitespace
                title = " ".join(self._current_title_parts).strip()
                # If title is empty, use the URL as a fallback
                if not title:
                    title = self._current_href
                
                self.bookmarks.append(Bookmark(self._current_href, title))
            
            # Reset state after processing the anchor tag
            self._in_anchor = False
            self._current_href = None
            self._current_title_parts = []

    def handle_data(self, data):
        if self._in_anchor:
            self._current_title_parts.append(data)

    def error(self, message):
        # Basic error logging for malformed HTML, without raising an exception
        print(f"Warning: HTML parsing error encountered: {message}")

# --- Core BookmarkGardener Logic ---
class BookmarkGardener:
    """
    Main class for processing bookmark HTML files.
    Handles parsing, deduplication, optional link checking, and output generation.
    """
    def __init__(self, input_html_path: str, output_html_path: str = None, output_csv_path: str = None,
                 check_links: bool = False, verbose: bool = False):
        self.input_html_path = input_html_path
        self.output_html_path = output_html_path
        self.output_csv_path = output_csv_path
        self.check_links = check_links
        self.verbose = verbose
        self.processed_bookmarks = []  # Stores the final list of unique bookmarks

    def _log(self, message: str):
        """Prints a message if verbose mode is enabled."""
        if self.verbose:
            print(f"[BookmarkGardener] {message}")

    def _parse_bookmarks_from_html(self) -> list[Bookmark]:
        """
        Parses the input HTML file to extract all bookmarks.
        """
        self._log(f"Parsing HTML file: {self.input_html_path}")
        try:
            with open(self.input_html_path, 'r', encoding='utf-8') as f:
                html_content = f.read()
            
            parser = BookmarkHTMLParser()
            parser.feed(html_content)
            parser.close() # Important to call close() to flush any buffered data
            
            self._log(f"Found {len(parser.bookmarks)} bookmarks during parsing.")
            return parser.bookmarks
        except FileNotFoundError:
            raise FileNotFoundError(f"Input HTML file not found: {self.input_html_path}")
        except UnicodeDecodeError as e:
            raise IOError(f"Error decoding HTML file. Try a different encoding if UTF-8 fails: {e}")
        except Exception as e:
            raise IOError(f"An unexpected error occurred while parsing HTML file {self.input_html_path}: {e}")

    def _deduplicate_bookmarks(self, bookmarks: list[Bookmark]) -> list[Bookmark]:
        """
        Removes duplicate bookmarks based on their URL. The first encountered bookmark
        for a unique URL is kept.
        """
        self._log("Deduplicating bookmarks...")
        deduplicated_list = []
        seen_urls = set()
        
        for bm in bookmarks:
            if bm.url not in seen_urls:
                deduplicated_list.append(bm)
                seen_urls.add(bm.url)
        
        self._log(f"Deduplication complete. Original: {len(bookmarks)}, Unique: {len(deduplicated_list)}")
        return deduplicated_list

    def _check_bookmark_link(self, bookmark: Bookmark):
        """
        Performs a network request (HEAD) to check if a bookmark's URL is reachable.
        Updates the bookmark's is_broken, status_code, and error_message attributes.
        """
        self._log(f"  Checking: {bookmark.url}")
        
        # Use HEAD request for efficiency, but fallback to GET if HEAD is not allowed/supported
        # Some servers might disallow HEAD or redirect HEAD requests incorrectly.
        methods_to_try = ['HEAD', 'GET'] 

        for method in methods_to_try:
            try:
                req = urllib.request.Request(bookmark.url, headers={'User-Agent': DEFAULT_USER_AGENT}, method=method)
                
                # urlopen handles redirects (3xx status codes) automatically for GET by default.
                # For HEAD, it might vary, but usually, it will resolve to the final status.
                with urllib.request.urlopen(req, timeout=NETWORK_TIMEOUT) as response:
                    bookmark.status_code = response.getcode()
                    
                    if 200 <= bookmark.status_code < 400:  # 2xx (success), 3xx (redirects handled internally by urlopen)
                        bookmark.is_broken = False
                        bookmark.error_message = None
                    else:
                        bookmark.is_broken = True
                        bookmark.error_message = f"HTTP Status {bookmark.status_code}"
                
                # If we succeeded, no need to try other methods or retries
                return

            except urllib.error.HTTPError as e:
                # This catches 4xx and 5xx errors
                bookmark.is_broken = True
                bookmark.status_code = e.code
                bookmark.error_message = f"HTTP Error {e.code}: {e.reason}"
                self._log(f"    {method} failed for {bookmark.url}: {bookmark.error_message}")
                if method == 'HEAD' and bookmark.status_code == 405: # Method Not Allowed for HEAD
                    self._log(f"    HEAD method not allowed, trying GET...")
                    continue # Try the next method (GET)
                break # Break retry loop for HTTP errors as they are often not transient
            
            except (urllib.error.URLError, TimeoutError) as e:
                # This catches network errors, DNS issues, connection refusals, timeouts
                error_type = "Timeout" if isinstance(e, TimeoutError) else "URL Error"
                error_reason = e.reason if hasattr(e, 'reason') else str(e)
                bookmark.is_broken = True
                bookmark.error_message = f"{error_type}: {error_reason}"
                self._log(f"    {method} failed for {bookmark.url}: {bookmark.error_message}")
                
                # Retry for transient network issues
                for attempt in range(RETRY_ATTEMPTS - 1): # Already tried once
                    self._log(f"    Retrying in {RETRY_DELAY} seconds (Attempt {attempt + 2}/{RETRY_ATTEMPTS})...")
                    time.sleep(RETRY_DELAY)
                    try:
                        req = urllib.request.Request(bookmark.url, headers={'User-Agent': DEFAULT_USER_AGENT}, method=method)
                        with urllib.request.urlopen(req, timeout=NETWORK_TIMEOUT) as response:
                            bookmark.status_code = response.getcode()
                            if 200 <= bookmark.status_code < 400:
                                bookmark.is_broken = False
                                bookmark.error_message = None
                            else:
                                bookmark.is_broken = True
                                bookmark.error_message = f"HTTP Status {bookmark.status_code} on retry"
                            return # Success on retry
                    except (urllib.error.URLError, TimeoutError, urllib.error.HTTPError) as retry_e:
                        retry_error_type = "Timeout" if isinstance(retry_e, TimeoutError) else "URL Error" if isinstance(retry_e, urllib.error.URLError) else "HTTP Error"
                        retry_error_reason = retry_e.reason if hasattr(retry_e, 'reason') else str(retry_e)
                        bookmark.error_message = f"{retry_error_type} on retry: {retry_error_reason}"
                        self._log(f"    Retry {attempt + 2} failed: {bookmark.error_message}")
                break # All retries failed for this method, move to next method if applicable or mark broken
            
            except Exception as e:
                # Catch any other unexpected errors during the request
                bookmark.is_broken = True
                bookmark.error_message = f"Unexpected Error: {e.__class__.__name__} - {e}"
                self._log(f"    Unexpected error for {bookmark.url}: {bookmark.error_message}")
                break # No point in retrying or trying other methods for unexpected errors
        
        # If execution reaches here, it means all methods and retries failed
        if bookmark.is_broken is None:
            bookmark.is_broken = True
            bookmark.error_message = "Failed to check link after all attempts."
        
        self._log(f"    Result: {bookmark.url} -> {'BROKEN' if bookmark.is_broken else 'OK' if bookmark.is_broken is not None else 'N/A'}")


    def _generate_html_output(self, bookmarks: list[Bookmark]):
        """
        Generates a new HTML bookmark file from the processed bookmarks.
        Only valid (not broken) bookmarks are included in this output.
        The output is structured to be compatible with browser imports.
        """
        if not self.output_html_path:
            return

        self._log(f"Generating cleaned HTML output to: {self.output_html_path}")
        html_output = io.StringIO()
        current_timestamp = int(time.time())
        current_date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        html_output.write('<!DOCTYPE NETSCAPE-Bookmark-file-1>\n')
        html_output.write('<!-- This is an automatically generated file by BookmarkGardener.\n')
        html_output.write('     It will be read and overwritten. DO NOT EDIT. -->\n')
        html_output.write('<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">\n')
        html_output.write('<TITLE>Bookmarks</TITLE>\n')
        html_output.write('<H1>Bookmarks</H1>\n')
        html_output.write('<DL><p>\n')
        html_output.write(f'    <DT><H3 ADD_DATE="{current_timestamp}" LAST_MODIFIED="{current_timestamp}">BookmarkGardener Cleaned Bookmarks ({current_date_str})</H3>\n')
        html_output.write('    <DL><p>\n')

        for bm in bookmarks:
            # We only include bookmarks that are not explicitly marked as broken.
            # This means valid links and links that were not checked.
            if bm.is_broken is not True:
                # Basic HTML entity escaping for title to prevent invalid HTML
                title = bm.title.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')
                html_output.write(
                    f'        <DT><A HREF="{bm.url}" ADD_DATE="{current_timestamp}" LAST_MODIFIED="{current_timestamp}">{title}</A>\n'
                )
        
        html_output.write('    </DL><p>\n')
        html_output.write('</DL><p>\n')

        try:
            with open(self.output_html_path, 'w', encoding='utf-8') as f:
                f.write(html_output.getvalue())
            self._log("HTML output generation complete.")
        except Exception as e:
            self._log(f"Error writing HTML output file: {e}")
            raise IOError(f"Failed to write HTML output file: {e}")

    def _generate_csv_output(self, bookmarks: list[Bookmark]):
        """
        Generates a CSV report summarizing all processed bookmarks, including their
        validation status (if link checking was performed).
        """
        if not self.output_csv_path:
            return

        self._log(f"Generating CSV report to: {self.output_csv_path}")
        try:
            with open(self.output_csv_path, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['URL', 'Title', 'Status', 'HTTP Status Code', 'Error Message']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                writer.writeheader()
                for bm in bookmarks:
                    status_text = "OK" if bm.is_broken is False else \
                                  "BROKEN" if bm.is_broken is True else \
                                  "NOT_CHECKED"
                    writer.writerow({
                        'URL': bm.url,
                        'Title': bm.title,
                        'Status': status_text,
                        'HTTP Status Code': bm.status_code if bm.status_code else '',
                        'Error Message': bm.error_message if bm.error_message else ''
                    })
            self._log("CSV report generation complete.")
        except Exception as e:
            self._log(f"Error writing CSV output file: {e}")
            raise IOError(f"Failed to write CSV output file: {e}")

    def run(self):
        """
        Executes the main bookmark processing workflow:
        1. Parses bookmarks from the input HTML file.
        2. Deduplicates bookmarks based on unique URLs.
        3. Optionally checks the reachability of each unique bookmark's URL.
        4. Generates a new cleaned HTML file and/or a detailed CSV report.
        """
        self._log("Starting BookmarkGardener processing...")

        # 1. Parse HTML
        all_bookmarks = self._parse_bookmarks_from_html()

        # 2. Deduplicate
        self.processed_bookmarks = self._deduplicate_bookmarks(all_bookmarks)

        # 3. Check links (optional)
        if self.check_links:
            self._log(f"Starting link validation for {len(self.processed_bookmarks)} unique bookmarks.")
            for i, bm in enumerate(self.processed_bookmarks):
                self._check_bookmark_link(bm)
                self._log(f"  [{i+1}/{len(self.processed_bookmarks)}] {bm.url} -> {'BROKEN' if bm.is_broken else 'OK' if bm.is_broken is not None else 'N/A'}")
                if i < len(self.processed_bookmarks) - 1: # Don't sleep after the last check
                    time.sleep(LINK_CHECK_INTERVAL)
            self._log("Link validation complete.")

        # 4. Generate outputs
        if self.output_html_path:
            # For HTML output, we only want the good ones (or unchecked ones if not checking)
            output_html_bookmarks = [bm for bm in self.processed_bookmarks if bm.is_broken is not True]
            self._log(f"Preparing to output {len(output_html_bookmarks)} valid/unchecked bookmarks to HTML.")
            self._generate_html_output(output_html_bookmarks)
        
        if self.output_csv_path:
            # For CSV output, we want all processed bookmarks with their status
            self._log(f"Preparing to output {len(self.processed_bookmarks)} bookmarks (including broken ones) to CSV.")
            self._generate_csv_output(self.processed_bookmarks)
            
        self._log("BookmarkGardener processing finished.")