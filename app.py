
from flask import Flask, render_template, request, redirect, url_for, session, abort, send_file
import requests
import os
import json
from datetime import datetime
import logging
from utils import storage

app = Flask(__name__)
app.secret_key = "2ec6e8492a9fad6ffc3da5603c70714d677c5732d3b4d12f74abf973a4cd6a6c"

# Discord OAuth2 settings
DISCORD_CLIENT_ID = "1401262869752057966"
DISCORD_CLIENT_SECRET = "KYXaugyy_9uNYA0DNetMi0oSP7jD0a6o"
# This will be dynamically set in the login route
DISCORD_API_ENDPOINT = 'https://discord.com/api/v10'

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.route('/')
def index():
    if 'user' not in session:
        return render_template('login.html')
    
    user = session['user']
    # Get user's transcripts
    transcripts = get_user_transcripts(user['id'])
    # Get categories from bot data
    categories = get_ticket_categories()
    
    return render_template('dashboard.html', user=user, transcripts=transcripts, categories=categories)

@app.route('/login')
def login():
    # Get current domain dynamically
    current_domain = request.headers.get('Host', 'localhost:5000')
    redirect_uri = f"https://{current_domain}/callback"
    
    # Properly encode the redirect URI
    from urllib.parse import quote
    encoded_redirect_uri = quote(redirect_uri, safe='')
    
    discord_login_url = (
        f"{DISCORD_API_ENDPOINT}/oauth2/authorize"
        f"?client_id={DISCORD_CLIENT_ID}"
        f"&redirect_uri={encoded_redirect_uri}"
        f"&response_type=code"
        f"&scope=identify"
    )
    
    logger.info(f"Redirecting to Discord OAuth with URI: {redirect_uri}")
    return redirect(discord_login_url)

@app.route('/callback')
def callback():
    code = request.args.get('code')
    error = request.args.get('error')
    
    if error:
        logger.error(f"Discord OAuth error: {error}")
        return f"OAuth Error: {error}", 400
    
    if not code:
        logger.error("No authorization code received")
        return "No authorization code received", 400
    
    # Exchange code for access token
    current_domain = request.headers.get('Host', 'localhost:5000')
    redirect_uri = f"https://{current_domain}/callback"
    
    data = {
        'client_id': DISCORD_CLIENT_ID,
        'client_secret': DISCORD_CLIENT_SECRET,
        'grant_type': 'authorization_code',
        'code': code,
        'redirect_uri': redirect_uri
    }
    
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    
    try:
        logger.info(f"Exchanging code for token with redirect_uri: {redirect_uri}")
        logger.info(f"Request data: client_id={DISCORD_CLIENT_ID}, redirect_uri={redirect_uri}")
        
        response = requests.post(f"{DISCORD_API_ENDPOINT}/oauth2/token", data=data, headers=headers)
        
        logger.info(f"Token response status: {response.status_code}")
        logger.info(f"Token response headers: {dict(response.headers)}")
        
        if response.status_code != 200:
            logger.error(f"Token exchange failed: {response.status_code} - {response.text}")
            try:
                error_json = response.json()
                logger.error(f"Error JSON: {error_json}")
            except:
                pass
            return f"Token exchange failed: Status {response.status_code} - {response.text}", 400
        
        token_data = response.json()
        logger.info("Successfully obtained access token")
        
        # Get user info
        user_headers = {'Authorization': f"Bearer {token_data['access_token']}"}
        user_response = requests.get(f"{DISCORD_API_ENDPOINT}/users/@me", headers=user_headers)
        
        if user_response.status_code != 200:
            logger.error(f"User info request failed: {user_response.status_code} - {user_response.text}")
            return f"Failed to get user info: {user_response.text}", 400
        
        user_data = user_response.json()
        logger.info(f"Successfully authenticated user: {user_data['username']}")
        
        # Store user in session
        session['user'] = {
            'id': user_data['id'],
            'username': user_data['username'],
            'discriminator': user_data.get('discriminator', '0'),
            'avatar': user_data['avatar']
        }
        
        return redirect(url_for('index'))
        
    except requests.RequestException as e:
        logger.error(f"OAuth request error: {e}")
        return f"OAuth request error: {str(e)}", 500
    except Exception as e:
        logger.error(f"Unexpected OAuth error: {e}")
        return f"Unexpected error: {str(e)}", 500

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/transcript/<ticket_number>')
def view_transcript(ticket_number):
    if 'user' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user']['id']
    
    # Check if user owns this transcript
    if not user_owns_transcript(user_id, ticket_number):
        abort(403)
    
    # Get transcript HTML content from database
    ticket_info = storage.get_ticket_info(ticket_number)
    if ticket_info and ticket_info.get('html_content'):
        logger.info(f"Serving transcript from database for ticket {ticket_number}")
        from flask import Response
        return Response(ticket_info['html_content'], mimetype='text/html')
    
    # Fallback to file system if not in database
    transcript_paths = [
        f"transcripts/html/{user_id}/ticket_{ticket_number}.html",
        f"static/transcripts/{user_id}/ticket_{ticket_number}.html"
    ]
    
    for transcript_path in transcript_paths:
        if os.path.exists(transcript_path):
            logger.info(f"Serving transcript from file: {transcript_path}")
            return send_file(transcript_path)
    
    logger.error(f"Transcript not found for ticket {ticket_number}, user {user_id}")
    abort(404)

def get_user_transcripts(user_id):
    """Get all transcripts for a specific user from database"""
    return storage.get_user_transcripts_from_db(user_id)

def get_ticket_categories():
    """Get available ticket categories"""
    return ['Dungeon Carry', 'Slayer Carry', 'General Support']

def user_owns_transcript(user_id, ticket_number):
    """Check if user owns the transcript - only they can view their own tickets"""
    try:
        ticket_info = storage.get_ticket_info(ticket_number)
        logger.info(f"Checking transcript ownership - User: {user_id}, Ticket: {ticket_number}")
        logger.info(f"Ticket info: {ticket_info}")
        
        # If ticket info exists in database, use that for validation
        if ticket_info:
            ticket_user_id = ticket_info.get('user_id')
            ticket_status = ticket_info.get('status')
            has_html = ticket_info.get('html_content') is not None
            
            logger.info(f"Database check - Ticket user: {ticket_user_id}, Current user: {user_id}, Status: {ticket_status}, Has HTML: {has_html}")
            
            return (ticket_user_id == str(user_id) and 
                    ticket_status == 'Closed' and 
                    has_html)
        
        # If no database info, check if transcript file exists for this user
        logger.warning(f"No ticket info found for ticket {ticket_number}, checking filesystem")
        transcript_paths = [
            f"transcripts/html/{user_id}/ticket_{ticket_number}.html",
            f"static/transcripts/{user_id}/ticket_{ticket_number}.html"
        ]
        
        for transcript_path in transcript_paths:
            if os.path.exists(transcript_path):
                logger.info(f"Found transcript file at {transcript_path} for user {user_id}")
                return True
        
        logger.warning(f"No transcript found for ticket {ticket_number} and user {user_id}")
        return False
        
    except Exception as e:
        logger.error(f"Error checking transcript ownership: {e}")
        return False

@app.route('/static/transcripts/<user_id>/<filename>')
def serve_transcript(user_id, filename):
    """Serve transcript files directly"""
    if 'user' not in session:
        abort(403)
    
    # Only allow users to access their own transcripts
    if session['user']['id'] != user_id:
        abort(403)
    
    transcript_path = f"static/transcripts/{user_id}/{filename}"
    if os.path.exists(transcript_path):
        return send_file(transcript_path)
    else:
        abort(404)

@app.route('/transcripts/<category>')
def transcripts_category(category):
    """Show transcripts filtered by category"""
    if 'user' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user']['id']
    all_transcripts = get_user_transcripts(user_id)
    
    # Filter transcripts by category
    category_map = {
        'slayer': 'Slayer Carry',
        'dungeon': 'Dungeon Carry'
    }
    
    if category not in category_map:
        abort(404)
    
    filtered_transcripts = [t for t in all_transcripts if t.get('category') == category_map[category]]
    
    return render_template('category_transcripts.html', 
                         transcripts=filtered_transcripts, 
                         category=category,
                         category_name=category_map[category],
                         user=session['user'])

@app.route('/analytics')
def analytics():
    """Show analytics and statistics"""
    if 'user' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user']['id']
    transcripts = get_user_transcripts(user_id)
    
    # Calculate analytics
    total_tickets = len(transcripts)
    slayer_count = len([t for t in transcripts if t.get('category') == 'Slayer Carry'])
    dungeon_count = len([t for t in transcripts if t.get('category') == 'Dungeon Carry'])
    
    # Calculate monthly data (mock data for now)
    monthly_data = {
        'Jan': 2, 'Feb': 1, 'Mar': 3, 'Apr': 0, 'May': 1, 'Jun': 2,
        'Jul': 4, 'Aug': total_tickets, 'Sep': 0, 'Oct': 0, 'Nov': 0, 'Dec': 0
    }
    
    analytics_data = {
        'total_tickets': total_tickets,
        'slayer_count': slayer_count,
        'dungeon_count': dungeon_count,
        'monthly_data': monthly_data,
        'most_used_category': 'Slayer Carry' if slayer_count > dungeon_count else 'Dungeon Carry'
    }
    
    return render_template('analytics.html', 
                         analytics=analytics_data,
                         transcripts=transcripts,
                         user=session['user'])

@app.route('/view-transcript/<ticket_number>')
def view_transcript_content(ticket_number):
    """Display transcript content using Discord-styled template"""
    if 'user' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user']['id']
    
    # Check if user owns this transcript
    if not user_owns_transcript(user_id, ticket_number):
        abort(403)
    
    # Get transcript data and parse it for Discord components
    transcript_data = parse_transcript_for_discord(user_id, ticket_number)
    
    if not transcript_data:
        logger.error(f"Transcript not found for ticket {ticket_number}, user {user_id}")
        abort(404)
    
    return render_template('transcript_viewer.html', **transcript_data)

def parse_transcript_for_discord(user_id, ticket_number):
    """Parse transcript data into Discord component format"""
    # First try to get from database
    ticket_info = storage.get_ticket_info(ticket_number)
    
    # Mock data structure - in a real implementation, you'd parse the actual transcript
    profiles = {
        "1084407458862223391": {
            "author": "Fakepixel",
            "avatar": "https://cdn.discordapp.com/avatars/1084407458862223391/0c71a15b9b1700cba6735e68865b200f.webp?size=64",
            "roleColor": "#f8bf43",
            "roleName": "Fakepixel Support Bot",
            "bot": True,
            "verified": False
        },
        "1309596101178818570": {
            "author": "Light Sujan!",
            "avatar": "https://cdn.discordapp.com/avatars/1309596101178818570/d63964054fe244b9389620fd29d8682f.webp?size=64",
            "roleColor": "#daa6f5",
            "roleName": "Support Employee",
            "bot": False,
            "verified": False
        },
        user_id: {
            "author": session['user']['username'],
            "avatar": f"https://cdn.discordapp.com/avatars/{user_id}/{session['user']['avatar']}.webp?size=64" if session['user']['avatar'] else None,
            "roleColor": "#000000",
            "bot": False,
            "verified": False
        }
    }
    
    # Sample messages - in real implementation, parse from HTML or stored data
    messages = [
        {
            "id": "1393447660370923541",
            "timestamp": "2025-07-12T04:23:31.238Z",
            "edited": False,
            "highlight": False,
            "author_id": "1084407458862223391",
            "content": "",
            "components": [
                [
                    {"type": "button", "style": "secondary", "label": "Get log"},
                    {"type": "button", "style": "destructive", "label": "Block the user in tickets"},
                    {"type": "button", "style": "destructive", "label": "Delete channel"}
                ]
            ]
        },
        {
            "id": "1393447661310574703",
            "timestamp": "2025-07-12T04:23:31.462Z",
            "edited": True,
            "highlight": False,
            "author_id": "1084407458862223391",
            "content": "",
            "embeds": [
                {
                    "color": "#5865f2",
                    "title": "Welcome! Carriers will be with you shortly.",
                    "description": "🏰 New Dungeon Carry Request\n```\n┌─────────────────────────────────┐\n│ Welcome to FxG Carry Service │\n└─────────────────────────────────┘\n```\n\n🎯 **Service Type:** Dungeon Carry\n🔖 **Ticket ID:** #{}\n👤 **Customer:** <@{}>\n\n📞 **Next Steps:**\n• One of our professional carriers will assist you shortly\n• Please provide any additional details if needed\n• Use priority settings only when absolutely necessary\n\n⏰ **Estimated Response Time:** 5-15 minutes\n\n📋 **Service Details:**\n🏰 Dungeon Carry Request\n**In-Game Name:** 11\n**Dungeon Floor:** 1\n**Quantity:** 1\n**Additional Notes:** None\n\nFakepixel Giveaways Carry Service •".format(ticket_number, user_id),
                    "footer_text": "Fakepixel Giveaways Carry Service"
                }
            ]
        }
    ]
    
    return {
        "title": f"Ticket #{ticket_number}",
        "profiles": profiles,
        "messages": messages,
        "guild_name": "Fakepixel Support",
        "channel_name": f"closed-{ticket_number}",
        "guild_icon": "https://cdn.discordapp.com/icons/1167924604573065288/cfbc13817a3768e2a8e1f727d5b99ef1.webp?size=128",
        "header_title": "Support Ticket",
        "back_url": url_for('index')
    }

if __name__ == '__main__':
    # Force use of port 5000 for consistency with webview
    port = 5000
    print(f"Starting Flask app on port {port}")
    try:
        app.run(host='0.0.0.0', port=port, debug=True)
    except OSError as e:
        logger.error(f"Port {port} is in use: {e}")
        print(f"Port {port} is in use. Please stop other processes using this port.")

