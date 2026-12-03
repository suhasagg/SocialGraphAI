import os, httpx
from .models import Post

class ConnectorError(Exception): pass

def collect(platform,query,limit):
    try:
        with httpx.Client(timeout=20,follow_redirects=False) as client:
            if platform=='x':
                token=os.getenv('X_BEARER_TOKEN')
                if not token: raise ConnectorError('X_BEARER_TOKEN is not configured')
                r=client.get('https://api.x.com/2/tweets/search/recent',headers={'Authorization':'Bearer '+token},params={'query':query,'max_results':limit,'tweet.fields':'created_at,public_metrics'}); r.raise_for_status()
                return [Post(platform='x',external_id=p['id'],text=p['text'],url='https://x.com/i/web/status/'+p['id'],published_at=p['created_at'],engagement=sum(p.get('public_metrics',{}).get(k,0) for k in ['like_count','retweet_count','reply_count','quote_count'])) for p in r.json().get('data',[])]
            key=os.getenv('YOUTUBE_API_KEY')
            if not key: raise ConnectorError('YOUTUBE_API_KEY is not configured')
            r=client.get('https://www.googleapis.com/youtube/v3/search',params={'key':key,'part':'snippet','type':'video','q':query,'maxResults':limit}); r.raise_for_status()
            return [Post(platform='youtube',external_id=p['id']['videoId'],text=p['snippet']['title']+'\n'+p['snippet']['description'],url='https://www.youtube.com/watch?v='+p['id']['videoId'],published_at=p['snippet']['publishedAt']) for p in r.json().get('items',[])]
    except ConnectorError: raise
    except httpx.HTTPStatusError as e: raise ConnectorError(f'Upstream HTTP {e.response.status_code}; check permissions and quota') from None
    except (httpx.HTTPError,ValueError,KeyError,TypeError): raise ConnectorError('Upstream unavailable or invalid response') from None
