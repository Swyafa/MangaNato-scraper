#!/usr/bin/env python3
"""
NatoManga Web Scraper
====================
This script scrapes manga data from natomanga.com, extracting information from:
1. Popular Manga section
2. Latest Manga section

The scraped data is saved to CSV files for easy analysis.

Requirements:
- requests
- beautifulsoup4
- csv (built-in)

Install required packages:
pip install requests beautifulsoup4
"""

import requests
from bs4 import BeautifulSoup
import csv
import time
from urllib.parse import urljoin, urlparse
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class NatoMangaScraper:
    def __init__(self, base_url="https://www.natomanga.com"):
        """
        Initialize the scraper with base URL and session
        
        Args:
            base_url (str): The base URL of the website to scrape
        """
        self.base_url = base_url
        self.session = requests.Session()
        # Set headers to mimic a real browser
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        })
    
    def get_page_content(self, url, max_retries=3):
        """
        Fetch page content with error handling and retries
        
        Args:
            url (str): URL to fetch
            max_retries (int): Maximum number of retry attempts
            
        Returns:
            BeautifulSoup object or None if failed
        """
        for attempt in range(max_retries):
            try:
                logger.info(f"Fetching: {url} (Attempt {attempt + 1})")
                response = self.session.get(url, timeout=10)
                response.raise_for_status()  # Raise an exception for bad status codes
                
                # Parse HTML with BeautifulSoup
                soup = BeautifulSoup(response.content, 'html.parser')
                return soup
                
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed (Attempt {attempt + 1}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff
                else:
                    logger.error(f"Failed to fetch {url} after {max_retries} attempts")
                    return None
            except Exception as e:
                logger.error(f"Unexpected error: {e}")
                return None
    
    def extract_popular_manga(self, soup):
        """
        Extract popular manga data from the homepage with enhanced debugging
        
        Args:
            soup (BeautifulSoup): Parsed HTML content
            
        Returns:
            list: List of dictionaries containing manga data
        """
        popular_manga = []
        
        try:
            logger.info("=== DEBUGGING POPULAR MANGA EXTRACTION ===")
            
            # Method 1: Look for slide container with Popular Manga
            slide_containers = soup.find_all('div', class_='slide')
            logger.info(f"Found {len(slide_containers)} slide containers")
            
            popular_slide = None
            for slide in slide_containers:
                title_h3 = slide.find('h3', class_='title update-slide')
                if title_h3:
                    title_text = title_h3.get_text(strip=True)
                    logger.info(f"Found slide with title: '{title_text}'")
                    if 'POPULAR' in title_text.upper():
                        popular_slide = slide
                        logger.info("✓ Found Popular Manga slide!")
                        break
            
            if not popular_slide:
                logger.warning("Popular manga slide not found, trying alternative methods...")
                
                # Method 2: Direct search for owl-demo
                carousel = soup.find('div', {'id': 'owl-demo'})
                logger.info(f"Direct owl-demo search: {'Found' if carousel else 'Not found'}")
                
                # Method 3: Search for any owl-carousel
                all_carousels = soup.find_all('div', class_='owl-carousel')
                logger.info(f"Found {len(all_carousels)} owl-carousel elements")
                
                if carousel:
                    popular_slide = carousel.parent  # Get parent container
                elif all_carousels:
                    carousel = all_carousels[0]  # Take the first one
                    popular_slide = carousel.parent
                else:
                    logger.error("No carousel found at all!")
                    return popular_manga
            
            # Find the owl-demo carousel container
            if popular_slide:
                carousel = popular_slide.find('div', {'id': 'owl-demo'}) or popular_slide.find('div', class_='owl-carousel')
            else:
                carousel = soup.find('div', {'id': 'owl-demo'}) or soup.find('div', class_='owl-carousel')
            
            if not carousel:
                logger.error("owl-demo/owl-carousel not found")
                return popular_manga
            
            logger.info("✓ Found carousel container")
            
            # Check for different wrapper structures
            wrapper_outer = carousel.find('div', class_='owl-wrapper-outer')
            logger.info(f"owl-wrapper-outer: {'Found' if wrapper_outer else 'Not found'}")
            
            if wrapper_outer:
                wrapper = wrapper_outer.find('div', class_='owl-wrapper')
                logger.info(f"owl-wrapper: {'Found' if wrapper else 'Not found'}")
                
                if wrapper:
                    owl_items = wrapper.find_all('div', class_='owl-item')
                else:
                    owl_items = wrapper_outer.find_all('div', class_='owl-item')
            else:
                # Try direct search in carousel
                owl_items = carousel.find_all('div', class_='owl-item')
            
            logger.info(f"Found {len(owl_items)} owl-item containers")
            
            if not owl_items:
                # Last resort: find any items with slide-caption
                all_items = soup.find_all('div', class_='item')
                logger.info(f"Fallback: Found {len(all_items)} item divs")
                
                # Filter for items with slide-caption
                owl_items = []
                for item in all_items:
                    if item.find('div', class_='slide-caption'):
                        owl_items.append(item)
                
                logger.info(f"Items with slide-caption: {len(owl_items)}")
            
            # Process each owl-item
            for i, owl_item in enumerate(owl_items):
                try:
                    logger.debug(f"Processing owl-item {i+1}")
                    
                    # Find the 'item' div within each owl-item (if it exists)
                    item_div = owl_item.find('div', class_='item')
                    if not item_div:
                        # owl_item might already be the item div
                        item_div = owl_item
                        logger.debug("No nested 'item' div found, using owl-item directly")
                    
                    manga_data = {}
                    
                    # Extract manga image and alt text
                    img = item_div.find('img')
                    if img:
                        manga_data['image_url'] = img.get('src', '').strip()
                        alt_name = img.get('alt', '').strip()
                        if alt_name:
                            manga_data['manga_name'] = alt_name
                            logger.debug(f"Found manga name from img alt: {alt_name}")
                    
                    # Find the slide-caption div within the item
                    caption = item_div.find('div', class_='slide-caption')
                    if not caption:
                        logger.debug(f"No slide-caption div found in item {i+1}")
                        continue
                    
                    logger.debug("✓ Found slide-caption")
                    
                    # Get manga name and link from h3 > a tag
                    h3_tag = caption.find('h3')
                    if h3_tag:
                        manga_link_tag = h3_tag.find('a')
                        if manga_link_tag:
                            manga_name = manga_link_tag.get_text(strip=True)
                            manga_data['manga_name'] = manga_name
                            href = manga_link_tag.get('href', '').strip()
                            if href:
                                manga_data['manga_link'] = href
                            logger.debug(f"Found manga from h3>a: {manga_name}")
                    
                    # Get chapter info from the separate <a> tag
                    chapter_link_tag = None
                    all_a_tags = caption.find_all('a')
                    logger.debug(f"Found {len(all_a_tags)} <a> tags in caption")
                    
                    for j, a_tag in enumerate(all_a_tags):
                        if a_tag.parent.name != 'h3' and a_tag.get('href'):
                            chapter_link_tag = a_tag
                            logger.debug(f"Using <a> tag {j+1} for chapter info")
                            break
                    
                    if chapter_link_tag:
                        chapter_text = chapter_link_tag.get_text(strip=True)
                        manga_data['latest_chapter'] = chapter_text
                        chapter_href = chapter_link_tag.get('href', '').strip()
                        if chapter_href:
                            manga_data['latest_chapter_link'] = chapter_href
                        logger.debug(f"Found chapter: {chapter_text}")
                    
                    # Only add if we have at least manga name
                    if manga_data.get('manga_name'):
                        popular_manga.append(manga_data)
                        logger.info(f"✅ Successfully extracted: {manga_data['manga_name']} - {manga_data.get('latest_chapter', 'No chapter')}")
                    else:
                        logger.warning(f"❌ Skipping item {i+1} - no manga name found")
                    
                except Exception as e:
                    logger.error(f"Error extracting popular manga item {i+1}: {e}")
                    continue
            
            logger.info(f"=== EXTRACTION COMPLETE: {len(popular_manga)} popular manga found ===")
                    
        except Exception as e:
            logger.error(f"Error in extract_popular_manga: {e}")
            import traceback
            logger.error(traceback.format_exc())
        
        return popular_manga
    
    def extract_latest_manga(self, soup):
        """
        Extract latest manga updates from the homepage
        
        Args:
            soup (BeautifulSoup): Parsed HTML content
            
        Returns:
            list: List of dictionaries containing manga update data
        """
        latest_manga = []
        
        try:
            # Find the <ul> tag that contains latest manga updates
            ul_container = soup.find('ul')
            if not ul_container:
                logger.warning("No <ul> container found for latest manga")
                # Fallback to looking for itemupdate divs directly
                update_items = soup.find_all('div', class_='itemupdate')
            else:
                # Find all latest manga update items within the <ul>
                update_items = ul_container.find_all('div', class_='itemupdate')
            
            # If still no items, try searching more broadly
            if not update_items:
                update_items = soup.find_all('div', class_='itemupdate')
            
            logger.info(f"Found {len(update_items)} latest manga update items")
            
            for item in update_items:
                try:
                    manga_data = {}
                    
                    # Extract manga name and link from h3 tag
                    h3_tag = item.find('h3')
                    if h3_tag:
                        manga_link_tag = h3_tag.find('a')
                        if manga_link_tag:
                            manga_data['manga_name'] = manga_link_tag.get_text(strip=True)
                            manga_href = manga_link_tag.get('href', '').strip()
                            if manga_href:
                                manga_data['manga_link'] = manga_href  # Should already be full URL
                    
                    # Extract chapter info from span tag
                    span_tag = item.find('span')
                    if span_tag:
                        # Get chapter link and info from <a> tag within span
                        chapter_link_tag = span_tag.find('a', class_='sts')
                        if chapter_link_tag:
                            chapter_href = chapter_link_tag.get('href', '').strip()
                            if chapter_href:
                                manga_data['chapter_link'] = chapter_href  # Should already be full URL
                            manga_data['chapter_info'] = chapter_link_tag.get_text(strip=True)
                    
                    # Extract update date from <i> tag (separate from span, as you mentioned)
                    # Look for <i> tag in the item (could be inside or outside span)
                    date_tag = item.find('i')
                    if date_tag:
                        manga_data['updated_date'] = date_tag.get_text(strip=True)
                    else:
                        # Fallback: sometimes the date might still be in span but in a different <i> tag
                        if span_tag:
                            date_in_span = span_tag.find('i')
                            if date_in_span:
                                manga_data['updated_date'] = date_in_span.get_text(strip=True)
                    
                    # Only add if we have at least manga name
                    if manga_data.get('manga_name'):
                        latest_manga.append(manga_data)
                        logger.debug(f"Extracted latest manga: {manga_data['manga_name']} - {manga_data.get('chapter_info', 'No chapter')} - {manga_data.get('updated_date', 'No date')}")
                    
                except Exception as e:
                    logger.error(f"Error extracting latest manga item: {e}")
                    continue
                    
        except Exception as e:
            logger.error(f"Error in extract_latest_manga: {e}")
        
        return latest_manga
    
    def save_to_csv(self, data, filename, fieldnames):
        """
        Save extracted data to CSV file with proper URL handling
        
        Args:
            data (list): List of dictionaries to save
            filename (str): Output CSV filename
            fieldnames (list): List of field names for CSV headers
        """
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames, quoting=csv.QUOTE_ALL)
                writer.writeheader()
                
                for row in data:
                    # Ensure all fieldnames exist in row, set empty string if missing
                    complete_row = {}
                    for field in fieldnames:
                        value = row.get(field, '')
                        # Clean up any potential issues with URLs
                        if isinstance(value, str):
                            value = value.strip()
                        complete_row[field] = value
                    writer.writerow(complete_row)
            
            logger.info(f"Successfully saved {len(data)} items to {filename}")
            
        except Exception as e:
            logger.error(f"Error saving to CSV {filename}: {e}")
    
    def save_names_and_chapters(self, popular_data, latest_data, filename="manga_names_and_chapters.txt"):
        """
        Save manga names and chapters to a simple text file
        
        Args:
            popular_data (list): Popular manga data
            latest_data (list): Latest manga data
            filename (str): Output text filename
        """
        try:
            with open(filename, 'w', encoding='utf-8') as txtfile:
                txtfile.write("NATOMANGA SCRAPER RESULTS\n")
                txtfile.write("=" * 50 + "\n\n")
                
                # Write Popular Manga section
                txtfile.write("POPULAR MANGA\n")
                txtfile.write("-" * 20 + "\n")
                
                if popular_data:
                    for i, manga in enumerate(popular_data, 1):
                        name = manga.get('manga_name', 'Unknown Title')
                        chapter = manga.get('latest_chapter', 'No Chapter Info')
                        txtfile.write(f"{i:2d}. {name}\n")
                        txtfile.write(f"    Latest: {chapter}\n\n")
                else:
                    txtfile.write("No popular manga found.\n\n")
                
                txtfile.write("\n" + "=" * 50 + "\n\n")
                
                # Write Latest Manga section
                txtfile.write("LATEST MANGA UPDATES\n")
                txtfile.write("-" * 25 + "\n")
                
                if latest_data:
                    for i, manga in enumerate(latest_data, 1):
                        name = manga.get('manga_name', 'Unknown Title')
                        chapter = manga.get('chapter_info', 'No Chapter Info')
                        date = manga.get('updated_date', 'No Date')
                        txtfile.write(f"{i:2d}. {name}\n")
                        txtfile.write(f"    Chapter: {chapter}\n")
                        txtfile.write(f"    Updated: {date}\n\n")
                else:
                    txtfile.write("No latest manga updates found.\n\n")
                
                # Write summary
                txtfile.write("\n" + "=" * 50 + "\n")
                txtfile.write("SUMMARY\n")
                txtfile.write("-" * 10 + "\n")
                txtfile.write(f"Popular Manga Found: {len(popular_data)}\n")
                txtfile.write(f"Latest Updates Found: {len(latest_data)}\n")
                txtfile.write(f"Total Manga Entries: {len(popular_data) + len(latest_data)}\n")
            
            logger.info(f"Successfully saved manga names and chapters to {filename}")
            
        except Exception as e:
            logger.error(f"Error saving names and chapters to {filename}: {e}")
    
    def scrape_all(self):
        """
        Main method to scrape all data and save to CSV files
        """
        logger.info("Starting NatoManga scraping...")
        
        # Get homepage content
        soup = self.get_page_content(self.base_url)
        if not soup:
            logger.error("Failed to fetch homepage. Exiting.")
            return
        
        # Extract popular manga data
        logger.info("Extracting popular manga data...")
        popular_manga = self.extract_popular_manga(soup)
        
        # Extract latest manga data
        logger.info("Extracting latest manga data...")
        latest_manga = self.extract_latest_manga(soup)
        
        # Save popular manga to CSV
        if popular_manga:
            popular_fieldnames = ['manga_name', 'manga_link', 'latest_chapter_link', 'latest_chapter', 'image_url']
            self.save_to_csv(popular_manga, 'popular_manga.csv', popular_fieldnames)
        else:
            logger.warning("No popular manga data to save")
        
        # Save latest manga to CSV
        if latest_manga:
            latest_fieldnames = ['manga_name', 'manga_link', 'chapter_link', 'chapter_info', 'updated_date']
            self.save_to_csv(latest_manga, 'latest_manga.csv', latest_fieldnames)
        else:
            logger.warning("No latest manga data to save")
        
        # Save names and chapters to text file
        self.save_names_and_chapters(popular_manga, latest_manga)
        
        logger.info(f"Scraping completed! Found {len(popular_manga)} popular manga and {len(latest_manga)} latest updates")


def main():
    """
    Main function to run the scraper
    """
    try:
        # Create scraper instance
        scraper = NatoMangaScraper()
        
        # Run the scraping process
        scraper.scrape_all()
        
        print("\n" + "="*50)
        print("SCRAPING COMPLETED!")
        print("="*50)
        print("Output files:")
        print("- popular_manga.csv: Contains popular manga data")
        print("- latest_manga.csv: Contains latest manga updates")
        print("- manga_names_and_chapters.txt: Simple list of manga names and chapters")
        print("="*50)
        
    except KeyboardInterrupt:
        logger.info("Scraping interrupted by user")
    except Exception as e:
        logger.error(f"Unexpected error in main: {e}")


if __name__ == "__main__":
    main()