"""
VortexPay · Dashboard Meta Ads
Versão para hospedagem online (Render.com / Railway / PythonAnywhere)
"""

import json
import os
from datetime import datetime
from flask import Flask, jsonify, request, send_file
import requests as http

app = Flask(__name__)

ACCESS_TOKEN  = os.environ.get('META_ACCESS_TOKEN', '')
AD_ACCOUNT_ID = os.environ.get('META_AD_ACCOUNT_ID', '')
API_VERSION   = 'v19.0'
BASE_URL      = f'https://graph.facebook.com/{API_VERSION}'

CONV_TYPES = {
    'lead',
    'offsite_conversion.fb_pixel_lead',
    'complete_registration',
    'offsite_conversion.fb_pixel_complete_registration',
    'contact',
    'offsite_conversion.fb_pixel_contact',
}


def score_ad(impressions, clicks, ctr):
    if clicks == 0 and impressions >= 500:
        return 1, 'MATAR'
    if ctr > 3:   return 3,  'ESCALAR'
    if ctr >= 1:  return 1,  'OBSERVAR'
    if ctr >= 0.5: return -1, 'REESCREVER'
    return -3, 'PAUSAR'


def extract_conversions(actions, cpa_list):
    total = sum(int(float(a.get('value', 0))) for a in (actions or []) if a.get('action_type') in CONV_TYPES)
    cpa = next((float(c.get('value', 0)) for c in (cpa_list or []) if c.get('action_type') in CONV_TYPES), 0.0)
    return total, round(cpa, 2)


def fetch_ads(preset=None, since=None, until=None):
    if not ACCESS_TOKEN or not AD_ACCOUNT_ID:
        return None, 'META_ACCESS_TOKEN ou META_AD_ACCOUNT_ID não configurados.'

    params = {
        'access_token': ACCESS_TOKEN,
        'level': 'ad',
        'fields': 'ad_id,ad_name,impressions,clicks,ctr,spend,campaign_name,adset_name,actions,cost_per_action_type',
        'limit': 200,
    }
    if preset:
        params['date_preset'] = preset
    elif since and until:
        params['time_range'] = json.dumps({'since': since, 'until': until})
    else:
        params['date_preset'] = 'last_7d'

    try:
        resp = http.get(f'{BASE_URL}/{AD_ACCOUNT_ID}/insights', params=params, timeout=15)
        data = resp.json()
    except Exception as e:
        return None, str(e)

    if 'error' in data:
        return None, data['error']['message']

    ads = []
    for ad in data.get('data', []):
        impressions = int(ad.get('impressions', 0))
        clicks      = int(ad.get('clicks', 0))
        ctr         = float(ad.get('ctr', 0))
        spend       = float(ad.get('spend', 0))
        score, action = score_ad(impressions, clicks, ctr)
        conversions, cpa = extract_conversions(ad.get('actions', []), ad.get('cost_per_action_type', []))
        cvr = round(conversions / clicks * 100, 2) if clicks > 0 else 0.0
        ads.append({
            'ad_id': ad.get('ad_id'), 'ad_name': ad.get('ad_name'),
            'campaign': ad.get('campaign_name'), 'adset': ad.get('adset_name'),
            'impressions': impressions, 'clicks': clicks,
            'ctr': round(ctr, 2), 'spend': round(spend, 2),
            'score': score, 'action': action,
            'conversions': conversions, 'cpa': cpa, 'cvr': cvr,
        })

    ads.sort(key=lambda x: x['score'], reverse=True)
    return ads, None


@app.route('/')
def index():
    return send_file('dashboard.html')


@app.route('/api/ads')
def api_ads():
    ads, error = fetch_ads(
        preset=request.args.get('preset'),
        since=request.args.get('since'),
        until=request.args.get('until'),
    )
    if error:
        return jsonify({'error': error})
    return jsonify({
        'pulled_at': datetime.now().isoformat(),
        'account_id': AD_ACCOUNT_ID,
        'total_ads': len(ads),
        'ads': ads,
    })


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8000))
    app.run(host='0.0.0.0', port=port)
