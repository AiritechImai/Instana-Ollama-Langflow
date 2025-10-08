# tools.py
import os
import re
import time
import requests
from langchain_core.tools import tool

@tool
def query_instana_application_data(query: str) -> str:
    '''
    Instana APIを呼び出して、指定されたクエリに一致するアプリケーションの情報を検索し、結果を返すツール。
    アプリケーション名や関連キーワードをクエリとして使用できる。
    '''
    # ... (この関数は変更なし) ...
    cleaned_query = query.strip()
    match = re.search(r'query=(["\'])(.*?)\1', cleaned_query)
    if match:
        search_term = match.group(2)
    else:
        search_term = cleaned_query.strip('"`\'')

    INSTANA_BASE_URL = os.getenv("INSTANA_BASE_URL")
    INSTANA_API_TOKEN = os.getenv("INSTANA_API_TOKEN")

    if not INSTANA_BASE_URL or not INSTANA_API_TOKEN:
        return "Error: Instana URL or API token is not set. Check .env file."

    api_url = f"{INSTANA_BASE_URL}/api/application-monitoring/applications"
    headers = {
        "Authorization": f"apiToken {INSTANA_API_TOKEN}",
        "Content-Type": "application/json"
    }
    params = {
        "name": search_term
    }

    print(f"🔍 Instana APIをクエリ中... URL: {api_url}, Query: {search_term}")

    try:
        response = requests.get(api_url, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        items = data.get('items', [])

        if not items:
            return f"No applications found matching '{search_term}'."

        found_count = len(items)
        app_summaries = [f"{{'label': '{item.get('label')}', 'id': '{item.get('id')}', 'type': '{item.get('boundaryScope')}'}}" for item in items[:5]]
        
        result = f"Found {found_count} application(s). Details of first {len(app_summaries)}: [{', '.join(app_summaries)}]"
        if found_count > 5:
            result += f" (and {found_count - 5} more...)"
        
        return result

    except requests.exceptions.RequestException as e:
        print(f"❌ APIリクエストエラー: {e}")
        return f"Error connecting to Instana API: {e}"
    except Exception as e:
        print(f"❌ 予期せぬエラー: {e}")
        return f"An unexpected error occurred while processing data: {e}"

@tool
def query_instana_events(input_str: str) -> str:
    """
    Instana APIを呼び出してイベント情報を検索するツール。
    入力は単一の文字列で、'query=...'と'window_size_seconds=...'の形式を含むことができる。
    例: "query=types:incident,issue window_size_seconds=3600"
    """
    input_str = input_str.strip('"`\'')
    
    # デフォルト値を設定
    query = ""
    window_size_seconds = 3600  # デフォルト1時間

    # 文字列からクエリを抽出
    query_match = re.search(r'query=([^\s]+)', input_str)
    if query_match:
        query = query_match.group(1)

    # 文字列から時間を抽出
    window_match = re.search(r'window_size_seconds=(\d+)', input_str)
    if window_match:
        window_size_seconds = int(window_match.group(1))

    INSTANA_BASE_URL = os.getenv("INSTANA_BASE_URL")
    INSTANA_API_TOKEN = os.getenv("INSTANA_API_TOKEN")

    if not INSTANA_BASE_URL or not INSTANA_API_TOKEN:
        return "Error: Instana URL or API token is not set. Check .env file."

    to_timestamp = int(time.time() * 1000)
    from_timestamp = to_timestamp - (window_size_seconds * 1000)

    api_url = f"{INSTANA_BASE_URL}/api/events"
    headers = {"Authorization": f"apiToken {INSTANA_API_TOKEN}"}
    params = {"from": from_timestamp, "to": to_timestamp, "query": query}

    print(f"🔍 Instana Events APIをクエリ中... URL: {api_url}, Params: {params}")

    try:
        response = requests.get(api_url, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        events = response.json()

        if not events:
            return f"No events found for query='{query}' in the last {window_size_seconds} seconds."

        event_summaries = [f"{{'type': '{e.get('type')}', 'title': '{e.get('title')}', 'severity': '{e.get('severity')}'}}" for e in events[:10]]
        result = f"Found {len(events)} event(s). Details: [{', '.join(event_summaries)}]"
        return result

    except requests.exceptions.RequestException as e:
        return f"Error connecting to Instana API: {e}"
    except Exception as e:
        return f"An unexpected error occurred: {e}"