import time
from typing import List, Optional, Dict, Union, Literal, Any
from dataclasses import dataclass, field
from urllib.parse import urlparse, urlunparse

@dataclass
class Bookmark:
    """
    Represents a single bookmark entry (an <a> tag) with its core attributes
    and optional validation status.

    Attributes:
        url (str): The URL of the bookmark.
        title (str): The display title of the bookmark. Defaults to an empty string.
        add_date (Optional[int]): Unix timestamp from the ADD_DATE attribute, if present.
        last_modified (Optional[int]): Unix timestamp from the LAST_MODIFIED attribute, if present.
        icon_uri (Optional[str]): URL to the favicon, if present.
        icon (Optional[str]): Base64 encoded icon string, if present.
        original_attributes (Dict[str, str]): A dictionary to store any other arbitrary
                                              attributes present on the <a> tag for reconstruction.

        validation_status (Optional[str]): Status after network request (e.g., "OK", "Broken",
                                           "Redirected", "Timeout", "Skipped").
        validation_http_status (Optional[int]): HTTP status code (e.g., 200, 301, 404, 500)
                                                 if a network check was performed.
        validation_redirect_url (Optional[str]): The URL the bookmark redirected to, if applicable.
        validation_error_message (Optional[str]): Specific error message for broken/timeout/other issues.
    """
    url: str
    title: str = "" 
    add_date: Optional[int] = None
    last_modified: Optional[int] = None
    icon_uri: Optional[str] = None
    icon: Optional[str] = None
    original_attributes: Dict[str, str] = field(default_factory=dict)

    validation_status: Optional[str] = None
    validation_http_status: Optional[int] = None
    validation_redirect_url: Optional[str] = None
    validation_error_message: Optional[str] = None

    @property
    def canonical_url(self) -> str:
        """
        Provides a canonical version of the URL for robust deduplication and comparison.
        This attempts to normalize common variations that point to the same resource by:
        - Lowercasing the scheme and netloc (domain).
        - Removing default port numbers (80 for http, 443 for https).
        - Stripping trailing slashes from paths (unless the path is just '/' or empty).
        - Removing URL fragments (e.g., #section) as they typically don't change content.
        - Note: Query parameters are kept as they often differentiate content.
                More aggressive normalization might involve sorting query parameters
                or removing specific tracking parameters, but this is sufficient
                for general deduplication.
        """
        parsed = urlparse(self.url)
        
        # Lowercase scheme and netloc for consistency
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()

        # Remove default ports
        if (scheme == 'http' and netloc.endswith(':80')) or \
           (scheme == 'https' and netloc.endswith(':443')):
            netloc = netloc.rsplit(':', 1)[0]
        
        # Strip trailing slash from path, but not if path is just '/' or empty
        path = parsed.path
        if path.endswith('/') and len(path) > 1:
            path = path.rstrip('/')
        
        # Reconstruct the URL, stripping the fragment
        # Query parameters are explicitly kept.
        return urlunparse(parsed._replace(
            scheme=scheme,
            netloc=netloc,
            path=path,
            fragment=''
        ))

    def __hash__(self) -> int:
        """
        Enables Bookmark objects to be used in sets and as dictionary keys,
        based on their canonical URL.
        """
        return hash(self.canonical_url)

    def __eq__(self, other: Any) -> bool:
        """
        Defines equality between Bookmark objects based on their canonical URL.
        """
        if not isinstance(other, Bookmark):
            return NotImplemented
        return self.canonical_url == other.canonical_url

    def to_csv_row(self) -> Dict[str, Any]:
        """
        Converts the bookmark data into a dictionary suitable for CSV output.
        Keys match common CSV column headers.
        """
        return {
            "url": self.url,
            "title": self.title if self.title else self.url, # Use URL as fallback if title is empty
            "add_date": self.add_date,
            "last_modified": self.last_modified,
            "icon_uri": self.icon_uri,
            "validation_status": self.validation_status,
            "validation_http_status": self.validation_http_status,
            "validation_redirect_url": self.validation_redirect_url,
            "validation_error_message": self.validation_error_message,
        }


@dataclass
class BookmarkNode:
    """
    Represents a node in the bookmark tree structure parsed from an HTML file.
    A node can be a root container, a folder, a single bookmark, or a separator.
    This hierarchical structure is essential for reconstructing the HTML output
    while preserving the original organization.

    Attributes:
        node_type (Literal["root", "folder", "bookmark", "separator"]): The type of node.
        title (Optional[str]): The title for folders (from H3 text) or bookmarks (from A text).
                               Defaults to None.
        add_date (Optional[int]): Unix timestamp from ADD_DATE attribute, if present.
        last_modified (Optional[int]): Unix timestamp from LAST_MODIFIED attribute, if present.
        original_attributes (Dict[str, str]): A dictionary to store any other arbitrary
                                              attributes present on the HTML tag (H3, A, HR)
                                              for reconstruction.
        children (List['BookmarkNode']): A list of child nodes. Applicable for 'root' and 'folder' types.
                                         Defaults to an empty list.
        bookmark (Optional[Bookmark]): A reference to a Bookmark object if this node_type is "bookmark".
                                       Defaults to None.
        original_html_tag_name (str): The original HTML element name (e.g., "DT", "H3", "A", "HR")
                                      used for parsing and reconstruction logic. Defaults to "".
    """
    node_type: Literal["root", "folder", "bookmark", "separator"]
    
    title: Optional[str] = None 
    add_date: Optional[int] = None 
    last_modified: Optional[int] = None 
    original_attributes: Dict[str, str] = field(default_factory=dict)
    
    children: List['BookmarkNode'] = field(default_factory=list)
    bookmark: Optional[Bookmark] = None

    original_html_tag_name: str = ""

    def __post_init__(self):
        """
        Performs validation after initialization to ensure structural consistency.
        """
        if self.node_type == "bookmark" and self.bookmark is None:
            raise ValueError("BookmarkNode of type 'bookmark' must have an associated 'bookmark' object.")
        if self.node_type != "bookmark" and self.bookmark is not None:
            # If a node is not a bookmark type, its 'bookmark' field should ideally be None.
            # This helps maintain logical consistency of the tree structure.
            self.bookmark = None 

    def __repr__(self):
        """
        Provides a more informative string representation for debugging.
        """
        if self.node_type == "bookmark" and self.bookmark:
            return f"BookmarkNode(type='{self.node_type}', title='{self.bookmark.title}', url='{self.bookmark.url}')"
        elif self.node_type == "folder":
            return f"BookmarkNode(type='{self.node_type}', title='{self.title}', children_count={len(self.children)})"
        else: # root or separator
            return f"BookmarkNode(type='{self.node_type}', children_count={len(self.children)})"

    @property
    def is_folder_or_root(self) -> bool:
        """Convenience property to check if the node can contain children."""
        return self.node_type in ["root", "folder"]

    @property
    def is_bookmark(self) -> bool:
        """Convenience property to check if the node represents a single bookmark."""
        return self.node_type == "bookmark"

    @property
    def is_separator(self) -> bool:
        """Convenience property to check if the node represents a separator."""
        return self.node_type == "separator"

    def get_all_bookmarks(self) -> List[Bookmark]:
        """
        Recursively collects all Bookmark objects found in this node and its children.
        This flattens the tree structure into a list of individual bookmarks.
        """
        bookmarks = []
        if self.is_bookmark and self.bookmark:
            bookmarks.append(self.bookmark)
        for child in self.children:
            bookmarks.extend(child.get_all_bookmarks())
        return bookmarks