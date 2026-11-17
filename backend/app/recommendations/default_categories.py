"""Predefined activity categories (FR-04): the interests users choose from in their
profile and the categories of listings.

The description is part of the text that is embedded for each category
(embeddings.category_text). With descriptions, more of the first 5
recommendations matched the user's interests in the check with the real
embedding service. The list is stored in the database with #24 and #28.
"""

from .models import Category

DEFAULT_CATEGORIES: tuple[Category, ...] = (
    Category("hiking", "Hiking", "walking on nature trails, in forests and mountains"),
    Category("camping", "Camping", "staying overnight outdoors in tents"),
    Category("cycling", "Cycling", "road and mountain bike rides"),
    Category("climbing", "Climbing", "indoor bouldering and outdoor rock climbing"),
    Category(
        "city_walks",
        "City walks",
        "guided or relaxed walks through city streets and historic districts",
    ),
    Category("board_games", "Board games", "board, card and strategy games played at a table"),
    Category(
        "laser_tag",
        "Laser tag & paintball",
        "team games with infrared guns or paintball markers, in an arena or outdoors",
    ),
    Category("concert", "Concerts", "going to live music performances together"),
    Category("trips", "Trips", "weekend and day trips to other cities and towns"),
    Category(
        "sports",
        "Sports",
        "team sports and running, such as football, basketball, volleyball and running groups",
    ),
)
