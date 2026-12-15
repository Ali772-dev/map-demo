Map Project - README
Overview:

This project is a dynamic web application designed to allow users to interact with a map interface, add markers, view favorite locations, and get route directions. The main goal of the project is to combine a Django backend with a fully interactive JavaScript front-end to provide a responsive, user-friendly mapping experience.

The project is built with Django for backend functionality, including database management for users, markers, and favorites, and Google Maps JavaScript API for map rendering, location tracking, and directions. The web application is mobile-responsive, allowing access from various devices.

Distinctiveness and Complexity:

This project is distinct from other course projects because it combines real-time geolocation tracking, marker management, favorites, and interactive route calculation in a single application. Unlike standard mapping projects, it also provides:

Sidebar details for each marker, including photos, address, coordinates, and phone numbers.

Ability to mark favorites, view favorite locations, and show markers on the map.

Integration of route calculation with driving and walking distances.

Dynamic updating of URL parameters for favorite markers while preserving the user’s last viewed location.

The project is complex because it involves coordination between backend database, front-end state management, Google Maps API services, and real-time geolocation tracking.

File Overview:

templates/map.html – Main HTML page with the map, sidebar, navigation bar, and favorite button.

static/locations/map.js – JavaScript code for initializing the map, handling markers, sidebar updates, user geolocation, and route directions.

views.py – Django views handling marker data, favorites, and API endpoints for checking/adding/removing favorites.

models.py – Django models for markers and favorite locations.

.env – Environment file containing the Google Maps API key and other sensitive information (not tracked in git).

requirements.txt – Lists required Python packages for running the project.

Functionality:

Map Display: The map opens at the last viewed location, not automatically at the user’s current location.

User Location: Clicking the “Show My Location” button centers the map on the user’s current position.

Markers: Users can place markers by clicking the map. Only one marker can be active at a time. Clicking a marker opens the sidebar with detailed information.

Sidebar: Displays name, address, coordinates, phone number, and photos (if available) for each marker. Includes buttons for adding/removing favorites and showing directions.

Favorites: Users can save favorite locations, view them, and display them on the map. URL parameters reflect the currently selected favorite.

Directions: Provides driving and walking directions from the user’s current location to the selected marker. The sidebar also shows distance and estimated time.

Dynamic Updates: Removing a favorite or closing the sidebar updates the URL and map state. Refreshing the page preserves the last viewed map position unless the user chooses to show their location.

How to Run:

Clone the project repository.

Install Python packages:

pip install -r requirements.txt


Create a .env file in the root directory and add your Google Maps API key:

GOOGLE_MAPS_API_KEY=YOUR_KEY_HERE


Run Django migrations:

python manage.py makemigrations
python manage.py migrate


Start the Django development server:

python manage.py runserver


Open http://127.0.0.1:8000/map/ in a web browser.

Future Development Opportunities

Add user reviews for markers.

Create categories for favorite locations.

Integrate real-time traffic data for routes.

Add animations and visual indicators to the map.

These enhancements can make the project even more interactive, visually appealing, and complex.

Additional Information

The project is mobile-friendly and adapts to different screen sizes.

All sensitive information (API keys) is stored in the .env file and not committed to the repository.

The front-end dynamically communicates with the backend via AJAX requests for favorites and marker data.