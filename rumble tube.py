#!/usr/bin/env python3
import sys
import json
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path
import yt_dlp as youtube_dl
import re

DATABASE_FILE = "rumble tube database.json"


def parse_arguments():
    """Parse command line arguments"""
    if len(sys.argv) != 3:
        print("Usage: python script.py <links>#<links> <channel> <date>")
        print("Example: python script.py 'link1#link2#link3' batman '23-12-15'")
        sys.exit(1)
    
    links = sys.argv[1].split('#')
    date_str = sys.argv[2]
    
    try:
        start_date = datetime.strptime(date_str, '%y-%m-%d')
    except ValueError:
        print("Error: Date must be in format yy-mm-dd (ex: 23-12-15)")
        sys.exit(1)
    
    return links, start_date

def setup_directories(home_dir):
    """Setup directories for videos and images"""
    
    # Base directory
    rumble_dir = os.path.join(home_dir, 'rumble')
    os.makedirs(rumble_dir, exist_ok=True)
    
    # Directories for videos and images
    videos_dir = os.path.join(rumble_dir, 'videos')
    img_dir = os.path.join(rumble_dir, 'img')
    
    os.makedirs(videos_dir, exist_ok=True)
    os.makedirs(img_dir, exist_ok=True)
    
    print(f"📁 Videos directory: {videos_dir}")
    print(f"🖼️  Images directory: {img_dir}")
    
    return videos_dir, img_dir

def sanitize_filename(filename):
    """Remove invalid characters from filenames"""
    return re.sub(r'[<>:"/\\|?*]', '', filename)

def download_and_save_video(video_url, video_number, videos_dir, img_dir):
    """Download video and save with numbered name"""
    
    ydl_opts = {
        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
        'outtmpl': os.path.join(videos_dir, '%(title)s.%(ext)s'),
        'writethumbnail': True,
        'writeinfojson': False,
        'quiet': False,
        'no_warnings': False,
        'ignoreerrors': True,
        'nooverwrites': True,
        'continuedl': True,
    }
    
    try:
        with youtube_dl.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=True)
            
            if not info:
                print(f"Error: Could not get video information from {video_url}")
                return None
            
            # Find downloaded files
            video_path = None
            thumbnail_path = None
            
            video_title = info.get('title', f'Video {video_number}')
            safe_title = sanitize_filename(video_title)
            
            # Search for files in temp dir
            for file in os.listdir(videos_dir):
                file_path = os.path.join(videos_dir, file)
                if file.endswith(('.mp4', '.webm', '.mkv', '.flv', '.avi', '.mov')):
                    video_path = file_path
                elif file.endswith(('.jpg', '.jpeg', '.png', '.webp')):
                    thumbnail_path = file_path
            
            if not video_path:
                # Fallback: search for any video file
                for file in os.listdir(videos_dir):
                    if file.endswith(('.mp4', '.webm', '.mkv', '.flv', '.avi', '.mov')):
                        video_path = os.path.join(videos_dir, file)
                        break
            
            # Final numbered names
            final_video_path = os.path.join(videos_dir, f'{video_number}.mp4')
            final_thumbnail_path = os.path.join(img_dir, f'{video_number}.jpg')
            
            # Rename video
            if video_path:
                shutil.copy2(video_path, final_video_path)
                print(f"  ✅ Video saved as: {video_number}.mp4")
            
            # Copy/Move and rename thumbnail
            if thumbnail_path:
                # Convert to .jpg if needed
                if thumbnail_path.lower().endswith(('.png', '.webp')):
                    try:
                        from PIL import Image
                        img = Image.open(thumbnail_path)
                        rgb_img = img.convert('RGB')
                        rgb_img.save(final_thumbnail_path, 'JPEG', quality=95)
                    except:
                        # Fallback: copy original file
                        shutil.copy2(thumbnail_path, final_thumbnail_path)
                else:
                    shutil.copy2(thumbnail_path, final_thumbnail_path)
                print(f"  🖼️  Thumbnail saved as: {video_number}.jpg")
            else:
                print(f"  ⚠️  Thumbnail not found for video {video_number}")
            
            metadata = {
                'title': video_title,
                'description': info.get('description', ''),
                'tags': info.get('tags', []),
                'video_path': final_video_path,
                'thumbnail_path': final_thumbnail_path if os.path.exists(final_thumbnail_path) else None,
                'duration': info.get('duration', 0),
                'original_url': video_url,
                'safe_title': safe_title,
                'video_number': video_number
            }
            
            return metadata
            
    except Exception as e:
        print(f"Error downloading video {video_url}: {str(e)}")
        # Clean temp directory in case of error
        return None

def create_upload_schedule(links, hours, quant_per_day, start_date):
    """Create upload schedule"""
    
    if len(hours) != quant_per_day:
        print(f"Warning: Number of hours ({len(hours)}) doesn't match quant4day ({quant_per_day})")
    
    upload_schedule = []
    current_date = start_date
    video_index = 0
    
    while video_index < len(links):
        for hour_idx in range(min(quant_per_day, len(hours))):
            if video_index >= len(links):
                break
            
            upload_datetime = datetime(
                current_date.year,
                current_date.month,
                current_date.day,
                hours[hour_idx]
            )
            
            upload_schedule.append({
                'video_url': links[video_index],
                'upload_datetime': upload_datetime,
                'upload_timestamp': upload_datetime.strftime('%Y-%m-%d %H:%M'),
                'formatted_timestamp': upload_datetime.strftime('%m/%d/%Y - %I:%M %p').lower(),
                'scheduled_date': upload_datetime.strftime('%Y-%m-%d'),
                'scheduled_hour': hours[hour_idx],
                'index': len(upload_schedule) + 1,
                'video_number': len(upload_schedule) + 1
            })
            
            video_index += 1
        
        current_date += timedelta(days=1)
    
    return upload_schedule

def save_videos_json(videos_data, output_path):
    """Save video data to separate JSON file"""
    def serialize_data(data):
        if isinstance(data, dict):
            return {k: serialize_data(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [serialize_data(item) for item in data]
        elif isinstance(data, datetime):
            return data.isoformat()
        elif isinstance(data, timedelta):
            return str(data)
        else:
            return data
    
    serialized_data = serialize_data(videos_data)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(serialized_data, f, indent=2, ensure_ascii=False)
    
    print(f"JSON with video data saved at: {output_path}")

def generate_rumble_js(videos_data, output_path, video_index):
    """Generate rumble.js file with video data"""
    js_template = '''// Rumble Uploader Script - COMPLETE VERSION
// Copy and paste ALL this code into the browser console
// on page: https://rumble.com/upload.php
// Make sure you're logged into Rumble!

const videos = %s;

// Settings
const config = {
    delayBetweenVideos: 30000, // 30 seconds between videos
    retryAttempts: 3,
    retryDelay: 5000,
    manualSelectionTimeout: 15000 // 15 seconds for manual selection
};

// Utilities
function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

// Main upload - internal function, not redefined globally
async function _uploadVideoInternal(videoData, index, total) {
    console.log(`\\n📤 [${index}/${total}] Starting upload for video ${videoData.video_number}`);
    console.log(`   🎬 Title: ${videoData.title.substring(0, 60)}...`);
    console.log(`   📅 Scheduled for: ${videoData.formatted_timestamp}`);
    
    try {
        // 1. Upload video file
        console.log("   📹 STEP 1: Select video file");
        console.log(`   📁 Path: ${videoData.video_path}`);
        
        const videoInput = document.querySelector("input[type='file'][name='Filedata']");
        if (!videoInput) {
            throw new Error("Video upload field not found. Make sure you're on https://rumble.com/upload.php");
        }
        
        videoInput.click()
        
        
        console.log("Waiting 5 seconds to select video")
        
        // Countdown
        for (let i = 5; i > 0; i--) {
            console.log(`   🕐 ${i}...`);
            await sleep(1000);
        }
        
        
        document.getElementById('customThumb').click()
        
        console.log("Waiting 5 seconds to select image")
        
        // Countdown
        for (let i = 5; i > 0; i--) {
            console.log(`   🕐 ${i}...`);
            await sleep(1000);
        }
        
        
        // 2. Fill title
        console.log("   📝 STEP 2: Filling title...");
        const titleInput = document.querySelector("input[name='title']");
        if (titleInput) {
            titleInput.value = videoData.title.substring(0, 100);
            titleInput.dispatchEvent(new Event('input', { bubbles: true }));
            console.log(`   ✅ Title filled: ${videoData.title.substring(0, 40)}...`);
        } else {
            console.log("   ⚠️  Title field not found");
        }
        
        // 3. Fill description
        console.log("   📄 STEP 3: Filling description...");
        const descInput = document.querySelector("textarea[name='description']");
        if (descInput && videoData.description && videoData.description.trim()) {
            const desc = videoData.description.substring(0, 5000);
            descInput.value = desc;
            descInput.dispatchEvent(new Event('input', { bubbles: true }));
            console.log(`   ✅ Description filled (${desc.length} characters)`);
        } else {
            console.log("   ⚠️  No description or field not found");
        }
        
        // 4. Add tags
        console.log("   🏷️  STEP 4: Adding tags...");
        const tagsInput = document.querySelector("input[name='tags']");
        if (tagsInput && videoData.tags && videoData.tags.length > 0) {
            const validTags = videoData.tags.filter(tag => typeof tag === 'string' && tag.length > 0);
            const tagsStr = validTags.slice(0, 10).join(', ');
            tagsInput.value = tagsStr;
            tagsInput.dispatchEvent(new Event('input', { bubbles: true }));
            console.log(`   ✅ Tags added: ${validTags.slice(0, 3).join(', ')}${validTags.length > 3 ? '...' : ''}`);
        } else {
            console.log("   ⚠️  No tags or field not found");
        }
        
        // 5. Configure publication date/time
        console.log("   ⏰ STEP 5: Setting up schedule...");
        
        // Enable scheduling
        const schedulerCheckbox = document.getElementById("scheduler");
        if (schedulerCheckbox) {
            if (!schedulerCheckbox.checked) {
                schedulerCheckbox.click();
                console.log("   ✅ Scheduling enabled");
                await sleep(1000);
            }
            
            // Fill date/time
            const datetimeInput = document.getElementById('scheduler_datetime');
            if (datetimeInput) {
                datetimeInput.value = videoData.formatted_timestamp;
                datetimeInput.dispatchEvent(new Event('input', { bubbles: true }));
                console.log(`   ✅ Date/time configured: ${videoData.formatted_timestamp}`);
            } else {
                console.log("   ⚠️  Date/time field not found");
            }
        } else {
            console.log("   ⚠️  Schedule checkbox not found");
        }
        
        // 6. Upload thumbnail (if available)
        if (videoData.thumbnail_path) {
            console.log("   🖼️  STEP 6: Uploading thumbnail...");
            console.log(`   📁 File: ${videoData.thumbnail_path.split('/').pop()}`);
            
            try {
                // Look for thumbnail field
                const thumbInput = document.querySelector("input[type='file'][name='thumbfile']");
                if (thumbInput) {
                    thumbInput.click();
                    console.log("   ⏳ Select thumbnail (10 seconds)...");
                    console.log("   👆 Select file: " + videoData.thumbnail_path.split('/').pop());
                    await sleep(10000);
                } else {
                    console.log("   ⚠️  Thumbnail field not found");
                }
            } catch (thumbError) {
                console.log("   ⚠️  Error trying to upload thumbnail:", thumbError.message);
            }
        } else {
            console.log("   ⚠️  No thumbnail available");
        }
        
        // 7. SELECT CATEGORIES
        console.log("   📂 STEP 7: Selecting categories...");
        
        // Select "Entertainment"
        const entertainmentOption = document.querySelector('div.select-option[data-label="''' + videos_data[video_index]['category_secondary'] +'''"]');
        if (entertainmentOption) {
            entertainmentOption.classList.add('highlight');
            entertainmentOption.click();
            console.log("   ✅ Category 'Entertainment' selected");
            await sleep(1000);
        } else {
            console.log("   ⚠️  Category 'Entertainment' not found");
        }
        
       
        const filmOption = document.querySelector('div.select-option[data-label="''' + videos_data[video_index]['category_primary'] +'''"]');
        if (filmOption) {
            filmOption.classList.add('highlight');
            filmOption.click();
            console.log("   ✅ Category 'Film & Movies' selected");
            await sleep(1000);
        } else {
            console.log("   ⚠️  Category 'Film & Movies' not found");
        }

        console.log("Waiting to click selects (5 seconds) ")

        for (let i = 5; i > 0; i--) {
            console.log(`   🕐 ${i}...`);
            await sleep(1000);
        }

        
        // 8. FINAL CHECK BEFORE PUBLISHING
        console.log("   ⚠️  STEP 8: FINAL CHECK");
        console.log("   🔍 Check if everything is correct:");
        console.log("       • Video selected correctly");
        console.log("       • Thumbnail selected (if applicable)");
        console.log("       • Title, description and tags filled");
        console.log("       • Schedule date/time configured");
        console.log("       • Categories selected");
        console.log("   ⏳ Waiting 15 seconds for final check...");
        
        // Countdown
        for (let i = 15; i > 0; i--) {
            console.log(`   🕐 ${i}...`);
            await sleep(1000);
        }
        
        console.log("   ✅ Final check completed. Proceeding with publication...");
        
        // 9. Publish
        console.log("   🚀 STEP 9: Publishing video...");
        
        // Find submit button
        const submitBtn = document.getElementById("submitForm");
        if (submitBtn) {
            submitBtn.click();
            console.log("   ✅ Publish button clicked");
            
            await sleep(1000)
            
            document.getElementById("crights").click()

            document.getElementById("cterms").click()
            

            document.getElementById('submitForm2').click()
            
            console.log("  Video submitted!!!");
            

            window.location.href = 'https://rumble.com/upload.php'
            
            // Check if redirected
            if (!window.location.href.includes('upload.php')) {
                console.log(`   🎉 VIDEO ${videoData.video_number} PUBLISHED SUCCESSFULLY!`);
                
                // Save to log
                const logEntry = {
                    video_number: videoData.video_number,
                    title: videoData.title,
                    url: window.location.href,
                    timestamp: new Date().toISOString(),
                    scheduled: videoData.upload_timestamp
                };
                
                if (!window.uploadLog) window.uploadLog = [];
                window.uploadLog.push(logEntry);
                localStorage.setItem('rumbleUploadLog', JSON.stringify(window.uploadLog));
                
                // Return to upload page for next video
                if (index < total) {
                    console.log("   🔄 Returning to upload page...");
                    window.location.href = 'https://rumble.com/upload.php';
                    await sleep(5000);
                }
                
                return true;
            } else {
                console.log("   ⚠️  Still on upload page. Check:");
                console.log("   • If there are error messages");
                console.log("   • If video was processed");
                console.log("   • If you need to wait longer");
                return false;
            }
        } else {
            console.log("   ❌ Publish button not found");
            console.log("   👀 Look manually for 'Publish' button and click it.");
            return false;
        }
        
    } catch (error) {
        console.log(`   ❌ ERROR in video ${videoData.video_number}: ${error.message}`);
        console.log("   💡 Tip: Check if you're on the correct page and if fields exist");
        return false;
    }
}

// Wrapper function for global use
const uploadVideo = async (videoData, index, total) => {
    return await _uploadVideoInternal(videoData, index, total);
};

// Main processing
async function processAllVideos() {
    console.log('🚀 STARTING RUMBLE AUTOMATIC UPLOAD');
    console.log(`📊 Total videos: ${videos.length}`);
    console.log('='.repeat(70));
    
    // Sort videos by number
    videos.sort((a, b) => a.video_number - b.video_number);
    
    // Initialize log
    if (!window.uploadLog) {
        const savedLog = localStorage.getItem('rumbleUploadLog');
        window.uploadLog = savedLog ? JSON.parse(savedLog) : [];
    }
    
    let successCount = 0;
    let failCount = 0;
    
    for (let i = 0; i < videos.length; i++) {
        const video = videos[i];
        let success = false;
        let attempts = 0;
        
        while (!success && attempts < config.retryAttempts) {
            attempts++;
            if (attempts > 1) {
                console.log(`\\n   🔄 ATTEMPT ${attempts}/${config.retryAttempts} for video ${video.video_number}`);
                await sleep(config.retryDelay);
            }
            
            success = await uploadVideo(video, i + 1, videos.length);
        }
        
        if (success) {
            successCount++;
        } else {
            failCount++;
            console.log(`\\n   ⚠️  SKIPPING video ${video.video_number} after ${config.retryAttempts} attempts`);
        }
        
        // Wait between videos (except last)
        if (i < videos.length - 1) {
            console.log(`\\n⏳ Waiting ${config.delayBetweenVideos/1000} seconds for next video...`);
            console.log('─'.repeat(70));
            await sleep(config.delayBetweenVideos);
        }
    }
    
    console.log('\\n='.repeat(70));
    console.log('✅ PROCESS COMPLETED!');
    console.log(`📋 SUMMARY:`);
    console.log(`   ✅ Successes: ${successCount}`);
    console.log(`   ❌ Failures: ${failCount}`);
    console.log(`   📊 Total: ${videos.length}`);
    console.log(`\\n📝 Log saved in localStorage (key: rumbleUploadLog)`);
    console.log(`💾 To export log: copy(JSON.stringify(window.uploadLog, null, 2))`);
}

// Function to test categories
function testCategories() {
    console.log('🧪 TESTING CATEGORY SELECTION');
    
    // Select "Entertainment"
    const entertainmentOption = document.querySelector('div.select-option[data-label="Entertainment"]');
    if (entertainmentOption) {
        entertainmentOption.classList.add('highlight');
        entertainmentOption.click();
        console.log('✅ Category "Entertainment" found and selected');
    } else {
        console.log('❌ Category "Entertainment" not found');
    }
    
    // Select "Film & Movies"
    const filmOption = document.querySelector('div.select-option[data-label="Film & Movies"]');
    if (filmOption) {
        filmOption.classList.add('highlight');
        filmOption.click();
        console.log('✅ Category "Film & Movies" found and selected');
    } else {
        console.log('❌ Category "Film & Movies" not found');
    }
    
    console.log('\\n📋 To manually verify:');
    console.log('   • Entertainment: ' + (entertainmentOption ? '✅ Found' : '❌ Not found'));
    console.log('   • Film & Movies: ' + (filmOption ? '✅ Found' : '❌ Not found'));
}

// Console interface
console.log('\\n✨ RUMBLE UPLOADER SCRIPT LOADED!');
console.log('📋 AVAILABLE COMMANDS:');
console.log('   • processAllVideos() - Start upload of all videos');
console.log('   • uploadVideo(videos[0], 1, videos.length) - Specific upload');
console.log('   • testCategories() - Test category selection');
console.log('   • window.uploadLog - View complete upload log');
console.log('   • localStorage.getItem("rumbleUploadLog") - View saved log');
console.log(`\\n📊 ${videos.length} videos loaded in 'videos' variable`);
console.log('\\n⚠️  IMPORTANT INSTRUCTIONS:');
console.log('   1. For each video, manually select the MP4 file');
console.log('   2. For each thumbnail, manually select the JPG file');
console.log('   3. The script will give time for each selection');
console.log('   4. Before publishing, there will be 10 seconds for verification');
console.log('   5. Keep the browser tab open');
console.log('\\n🎯 To start: TYPE -> processAllVideos()');
console.log('='.repeat(70));

// Export functions globally - NO RECURSION
window.processAllVideos = processAllVideos;
window.videos = videos;
window.uploadVideo = uploadVideo; // Now safe, no recursion
window.testCategories = testCategories;
'''
    
    # Prepare data for JSON
    def prepare_for_json(data):
        if isinstance(data, dict):
            return {k: prepare_for_json(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [prepare_for_json(item) for item in data]
        elif isinstance(data, datetime):
            return data.isoformat()
        else:
            return data
    
    prepared_data = prepare_for_json(videos_data)
    
    # Convert to JSON string
    videos_json = json.dumps(prepared_data, indent=2, ensure_ascii=False)
    
    # Generate JS content
    js_content = js_template % videos_json
    
    # Save file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(js_content)
    
    print(f"rumble.js file generated at: {output_path}")


def _get_hours_array(key, data):
    """
    Helper function to check and request a list of integers
    separated by commas for the 'hours' key.
    """
    # 1. Check if 'hours' key exists and is valid (list of positive integers)
    if key in data and isinstance(data[key], list) and all(isinstance(h, int) and h > 0 for h in data[key]):
        hours_list = data[key]
        print(f"Key '{key}' found: {hours_list}")
        return hours_list
    else:
        while True:
            # 2. Request user input
            print(f"\n--- '{key}' Configuration ---")
            print("Key 'hours' not found or invalid.")
            user_input = input("Enter processing hours, separated by commas (Ex: 8,12,16): ")
            
            if not user_input.strip():
                print("Empty input. Please enter at least one number.")
                continue
            
            # 3. Process and validate input
            parts = [part.strip() for part in user_input.split(',')]
            valid_hours = []
            has_error = False

            for part in parts:
                try:
                    value = int(part)
                    if value <= 0:
                        print(f"Error: All numbers must be positive integers. Found: {value}")
                        has_error = True
                        break
                    valid_hours.append(value)
                except ValueError:
                    print(f"Error: Invalid input. '{part}' is not an integer.")
                    has_error = True
                    break
            
            if has_error:
                continue # Return to beginning of loop
            
            # 4. Save and return valid values
            return valid_hours

def _get_key_value(key, data):
    """
    Helper function to check and request a list of integers
    separated by commas for the 'hours' key.
    """
    # 1. Check if 'hours' key exists and is valid (list of positive integers)
    if key in data:
        return data[key]
    else:
        while True:
            # 2. Request user input
            print(f"\n--- '{key}' Configuration ---")
            print("Not found!!!")
            user_input = input(f"Enter the {key}")
            
            if not user_input.strip():
                print("Empty input. Please enter at least one number.")
                continue
            
            return user_input


def get_home_dir():
    """
    Check if rumble tube database.json exists and contains 'home_dir' and 'hours'.
    If not, request user input and save.
    'quant4day' is defined as the size of the 'hours' array.
    Returns expanded 'home_dir' path and settings.
    """
    data = {}
    home_dir = None
    
    # 1. Try to load rumble tube database.json file (Same logic as before)
    if os.path.exists(DATABASE_FILE):
        print(f"\n--- Loading Settings ---")
        try:
            with open(DATABASE_FILE, 'r') as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError):
            print(f"Warning: Problem reading '{DATABASE_FILE}'. Creating new settings.")
            data = {}
    else:
        print(f"\n--- Creating Settings ---")

    # 2. Check and Configure 'home_dir' (Same logic as before)
    if 'home_dir' in data and data['home_dir']:
        home_dir_stored = data['home_dir']
        home_dir = os.path.expanduser(home_dir_stored)
        print(f"Initial directory: {home_dir}")
    else:
        print("\n--- 'home_dir' Configuration ---")
        user_input = input("Please enter the path to the initial directory (ex: ~/Documents): ")
        if not user_input:
            print("Empty input. Exiting.")
            return None, None, None
        
        home_dir = os.path.expanduser(user_input)
        data['home_dir'] = user_input
        print(f"Expanded 'home_dir' path: {home_dir}")

    # 3. Check and Configure 'hours' and 'Categories' 
    hours = _get_hours_array('hours', data)

    category_primary = _get_key_value('category_primary', data)
    data['category_primary'] = category_primary

    category_secondary = _get_key_value('category_secondary', data)
    data['category_secondary'] = category_secondary

    
    # If function returns None (impossible with loop, but for safety)
    if hours is None:
        return home_dir, None, None

    # 4. Configure 'quant4day' (Size of 'hours' array)
    quant4day = len(hours)
    data['quant4day'] = quant4day
    print(f"\nKey 'quant4day' automatically set to size of 'hours': {quant4day}")

    # 5. Save changes to JSON file
    try:
        with open(DATABASE_FILE, 'w') as f:
            json.dump(data, f, indent=4)
        print(f"'{DATABASE_FILE}' updated successfully.")
    except IOError as e:
        print(f"Error writing to '{DATABASE_FILE}': {e}")
        return None, None, None

    # Return main directory and settings 
    return home_dir, hours, quant4day, category_primary, category_secondary


def main():
    print("=== RUMBLE VIDEO PROCESSOR (JS EDITION) ===\n")

    # check database
    home_dir, hours, quant4day, category_primary, category_secondary = get_home_dir()

    
    
    # 1. Parse arguments
    links, start_date = parse_arguments()
    print(f"📊 Videos to process: {len(links)}")
    print(f"📅 Initial date: {start_date.strftime('%Y-%m-%d')}")
    
    
    # 3. Create schedule
    print("\n📅 Creating schedule...")
    upload_schedule = create_upload_schedule(links,hours, quant4day, start_date)
    
    # 4. Setup directories
    print("\n📁 Setting up directories...")
    videos_dir, img_dir = setup_directories(home_dir)
    
    # 5. Clean old directories (optional)
    print("\n🧹 Cleaning old directories...")
    for f in os.listdir(videos_dir):
        if f.endswith('.mp4'):
            os.remove(os.path.join(videos_dir, f))
    for f in os.listdir(img_dir):
        if f.endswith(('.jpg', '.jpeg', '.png')):
            os.remove(os.path.join(img_dir, f))
    
    # 6. Download videos and save with numbered names
    print(f"\n⬇️  Downloading {len(upload_schedule)} videos...")
    videos_data = []
    
    for i, schedule_item in enumerate(upload_schedule, 1):
        print(f"\n[{i}/{len(upload_schedule)}] Processing video {i}:")
        print(f"   🔗 URL: {schedule_item['video_url']}")
        print(f"   📅 Scheduled: {schedule_item['formatted_timestamp']}")
        schedule_item['category_primary'] = category_primary
        schedule_item['category_secondary'] = category_secondary
        print(f"Primary Category: {schedule_item['category_primary']}")
        print(f"Secondary Category: {schedule_item['category_secondary']}")
        
        # Download and save video
        metadata = download_and_save_video(
            schedule_item['video_url'], 
            i,  # Video number
            videos_dir, 
            img_dir
        )
        
        if metadata:
            # Convert datetime to string
            schedule_item_serializable = schedule_item.copy()
            schedule_item_serializable['upload_datetime'] = schedule_item_serializable['upload_datetime'].isoformat()
            
            # Combine metadata with schedule data
            video_info = {
                **metadata,
                **schedule_item_serializable,
                'video_number': i
            }
            videos_data.append(video_info)
            print(f"   ✅ Video {i} processed successfully!")
        else:
            print(f"   ❌ Failed to process video {i}")
    
    # 7. Generate files
    if videos_data:
        print(f"\n📄 Generating files...")
        
        rumble_dir = os.path.join(home_dir, 'rumble')
        
        # File paths
        json_path = os.path.join(rumble_dir, 'videos_data.json')
        js_path = os.path.join(home_dir, 'rumble.js')
        
        # Save JSON
        input(videos_data)
        save_videos_json(videos_data, json_path)
        
        # Generate JS
        generate_rumble_js(videos_data, js_path, i -1 )
        
        print(f"\n{'='*70}")
        print("✅ PROCESS COMPLETED!")
        print(f"{'='*70}")
        print(f"📊 Processed videos: {len(videos_data)}")
        print(f"📁 Videos saved at: {videos_dir}")
        print(f"🖼️  Thumbnails saved at: {img_dir}")
        print(f"📄 JSON saved at: {json_path}")
        print(f"📜 JS script saved at: {js_path}")
        
        # List generated files
        print(f"\n📋 GENERATED FILES:")
        for i in range(1, len(videos_data) + 1):
            video_file = os.path.join(videos_dir, f'{i}.mp4')
            img_file = os.path.join(img_dir, f'{i}.jpg')
            
            video_exists = os.path.exists(video_file)
            img_exists = os.path.exists(img_file)
            
            print(f"   Video {i}: {'✅' if video_exists else '❌'} {i}.mp4 | Thumbnail: {'✅' if img_exists else '❌'} {i}.jpg")
        
        print(f"\n🎯 NEXT STEPS:")
        print(f"1. 📂 Open folder: {videos_dir}")
        print(f"2. 🌐 Open browser and log into Rumble")
        print(f"3. 🔗 Access: https://rumble.com/upload.php")
        print(f"4. 🛠️  Open Console (F12 → Console)")
        print(f"5. 📄 Open file: {js_path}")
        print(f"6. 📋 Copy ALL content")
        print(f"7. 📝 Paste into browser Console")
        print(f"8. 🚀 Type: processAllVideos()")
        print(f"9. ⏳ Follow instructions in console")
        
        
        print(f"\n💡 IMPORTANT TIPS:")
        print(f"   • Keep browser tab open during entire process")
        print(f"   • For each video, select corresponding file (1.mp4, 2.mp4, etc.)")
        print(f"   • For each thumbnail, select corresponding file (1.jpg, 2.jpg, etc.)")
        print(f"   • Use the 10-second check to ensure everything is correct")
        
    else:
        print("\n❌ No videos were successfully processed.")

if __name__ == "__main__":
    main()