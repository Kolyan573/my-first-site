import os
import random
from pathlib import Path
import requests
from config_local import read_token
from offline import select_local
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import streamlit as st
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name('.env'), override=True)
API = 'https://api.themoviedb.org/3/discover/movie'
POSTERS = 'https://image.tmdb.org/t/p/w500'
MOODS = {'😂 Посмеяться': '35', '😱 Испугаться': '27|53', '❤️ Романтика': '10749', '🚀 Приключения': '12|28', '🤯 Подумать': '18|9648|878', '😌 Расслабиться': '35|10751|16'}
COMPANIES = ['👤 Один / одна', '❤️ Вдвоём', '👨‍👩‍👧 С семьёй', '🎉 С друзьями']


def get_movies(mood, company, min_rating, year_from, count=3, surprise=False, session=None):
    token = read_token()
    if not token:
        raise ValueError('Укажи TMDB_TOKEN в локальном файле .env.')
    genres = '10751|16' if company == COMPANIES[2] else MOODS[mood]
    params = {'language': 'ru-RU', 'sort_by': 'popularity.desc', 'include_adult': 'false', 'with_genres': genres,
              'vote_average.gte': min_rating, 'vote_count.gte': 200, 'primary_release_date.gte': f'{year_from}-01-01',
              'page': random.randint(1, 3) if surprise else 1}
    client = session or requests.Session()
    response = client.get(API, headers={'Authorization': f'Bearer {token}', 'accept': 'application/json'},
                          params=params, timeout=(3, 5))
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get('results'), list):
        raise ValueError('API вернул ответ без списка фильмов.')
    movies = data['results'][:]
    random.shuffle(movies)
    return movies[:count], data


st.set_page_config(page_title='MovieMatch', page_icon='🎬', layout='wide')
st.title('🎬 MovieMatch')
st.caption('Подбор фильмов по настроению с помощью TMDB API')
st.write('Выбери настроение и компанию. Фильмы поступают из TMDB после нажатия кнопки.')
with st.form('filters'):
    left, right = st.columns(2)
    with left:
        mood = st.selectbox('Настроение', list(MOODS))
        company = st.radio('С кем смотрим?', COMPANIES)
    with right:
        rating = st.slider('Минимальный рейтинг', 5.0, 9.0, 7.0, 0.1)
        year = st.number_input('Год выхода не раньше', 1980, 2100, 2010)
        count = st.slider('Сколько фильмов показать', 3, 6, 3)
    search = st.form_submit_button('🎬 Подобрать фильмы', type='primary')
    surprise = st.form_submit_button('🎲 Удиви меня')

if search or surprise:
    try:
        with st.spinner('Запрашиваем TMDB...'):
            movies, raw = get_movies(mood, company, rating, int(year), count, surprise)
        st.session_state['found'] = (movies, raw, mood, company, rating, year)
    except (requests.RequestException, ValueError) as error:
        genres = '10751|16' if company == COMPANIES[2] else MOODS[mood]
        pool = select_local(genres, year)
        random.shuffle(pool)
        status = getattr(getattr(error, 'response', None), 'status_code', None)
        reason = f'HTTP {status}' if status else ('токен отсутствует' if not read_token() else 'нет ответа API')
        raw = {'offline': True, 'reason': reason}
        st.session_state['found'] = (pool[:count], raw, mood, company, rating, year)

if 'found' in st.session_state:
    movies, raw, chosen_mood, chosen_company, chosen_rating, chosen_year = st.session_state['found']
    offline = raw.get('offline', False)
    if offline:
        st.warning('Локальная подборка · ' + raw['reason'] + '. Учтены жанр и год. Рейтинг и постеры доступны при связи с TMDB.')
    if not movies:
        st.warning('Фильмов не найдено. Снизь рейтинг или измени год и настроение.')
    else:
        st.subheader('Твои рекомендации')
        for column, movie in zip(st.columns(len(movies)), movies):
            with column:
                if movie.get('poster_path'):
                    st.image(POSTERS + movie['poster_path'], use_container_width=True)
                elif not offline:
                    st.info('Постер отсутствует')
                st.markdown('### ' + str(movie.get('title') or 'Без названия'))
                if offline:
                    st.write(movie["release_date"])
                else:
                    st.write(f"⭐ {float(movie.get('vote_average') or 0):.1f} · {(movie.get('release_date') or '????')[:4]}")
                st.write(movie.get('overview') or 'Описание отсутствует.')
                if not offline:
                    st.caption(f'Почему подходит: {chosen_mood}, {chosen_company.lower()}, рейтинг от {chosen_rating}, год от {chosen_year}.')
                if movie.get('id'):
                    st.link_button('Страница фильма в TMDB', f"https://www.themoviedb.org/movie/{movie['id']}")
    if not offline:
        with st.expander('🔍 Сырой JSON от TMDB'):
            st.json(raw)

st.divider()
st.caption('This product uses the TMDB API but is not endorsed or certified by TMDB.')
