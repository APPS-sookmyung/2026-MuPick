import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import MusicalCard from '../components/MusicalCard';
import './RecommendPage.css';

const API_URL = import.meta.env.VITE_API_URL;

export default function RecommendPage({ favorites = [] }) {
  const navigate = useNavigate();

  const [meta, setMeta] = useState({
    genres: [],
    features: [],
    volumes: [],
    productions: [],
  });

  const [selectedGenres, setSelectedGenres] = useState([]);
  const [selectedFeatures, setSelectedFeatures] = useState([]);
  const [selectedVolume, setSelectedVolume] = useState('');
  const [selectedProduction, setSelectedProduction] = useState('');
  const [showTasteSelection, setShowTasteSelection] = useState(false);
  const [randomMusical, setRandomMusical] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // 찜한 작품이 있으면 결과 페이지로 바로 이동
  useEffect(() => {
    if (favorites.length > 0) {
      navigate('/recommend/result', { replace: true });
    }
  }, [favorites, navigate]);

  // 취향 선택지와 랜덤 작품 불러오기
  useEffect(() => {
    if (favorites.length > 0) return;
    const fetchInitialData = async () => {
      try {
        const [metaResponse, performancesResponse] = await Promise.all([
          fetch(`${API_URL}/recommend/meta`),
          fetch(`${API_URL}/performances`),
        ]);

        if (!metaResponse.ok || !performancesResponse.ok) {
          throw new Error('추천 데이터를 불러오지 못했습니다.');
        }

        const metaData = await metaResponse.json();
        const performances = await performancesResponse.json();

        setMeta(metaData);

        if (performances.length > 0) {
          const randomIndex = Math.floor(
            Math.random() * performances.length
          );
          setRandomMusical(performances[randomIndex]);
        }
      } catch (err) {
        console.error('초기 데이터 조회 실패:', err);
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchInitialData();
  }, [favorites.length]);

  // 선택 항목 토글
  const toggleSelection = (value, setSelected) => {
    setSelected((prev) =>
      prev.includes(value)
        ? prev.filter((item) => item !== value)
        : [...prev, value]
    );
  };

  // 취향 저장 후 결과 페이지로 이동
  const handleProfileRecommend = () => {
    if (
      selectedGenres.length === 0 &&
      selectedFeatures.length === 0 &&
      !selectedVolume &&
      !selectedProduction
    ) {
      alert('장르, 태그, 규모, 프로덕션 중 하나 이상 선택해 주세요.');
      return;
    }

    const profile = {
      genres: selectedGenres,
      features: selectedFeatures,
      volume: selectedVolume || null,
      production: selectedProduction || null,
    };

    sessionStorage.setItem('recommendProfile', JSON.stringify(profile));

    navigate('/recommend/result');
  };

  if (loading) {
    return (
      <div className="recommend-container">
        <h2 className="page-title">맞춤형 추천</h2>
        <p>추천 데이터를 불러오는 중입니다...</p>
      </div>
    );
  }

  return (
    <div className="recommend-container">
      <h2 className="page-title">맞춤형 추천</h2>

      {error && <p className="recommend-error">{error}</p>}

      <div className="recommend-start-layout">
        <section className="taste-section">
          {!showTasteSelection ? (
            <>
              <p className="recommend-intro">
                아직 찜한 작품이 없어요. 마음에 드는 뮤지컬을 찜하거나
                취향을 선택해 보세요!
              </p>

              <button
                className="taste-submit"
                onClick={() => setShowTasteSelection(true)}
              >
                내 취향으로 뮤지컬 찾기
              </button>
            </>
          ) : (
            <>
              <h3>뮤지컬 취향 선택 (1개 이상 선택)</h3>
              <div className="taste-group">
                <h4>장르</h4>
                <div className="taste-options">
                  {meta.genres.map((genre) => (
                    <button
                      key={genre}
                      type="button"
                      className={`taste-option ${
                        selectedGenres.includes(genre) ? 'selected' : ''
                      }`}
                      onClick={() => toggleSelection(genre, setSelectedGenres)}
                    >
                      {genre}
                    </button>
                  ))}
                </div>
              </div>

              <div className="taste-group">
                <h4>태그</h4>
                <div className="taste-options">
                  {meta.features.map((feature) => (
                    <button
                      key={feature}
                      type="button"
                      className={`taste-option ${
                        selectedFeatures.includes(feature) ? 'selected' : ''
                      }`}
                      onClick={() => toggleSelection(feature, setSelectedFeatures)}
                    >
                      {feature}
                    </button>
                  ))}
                </div>
              </div>

              <div className="taste-group">
                <h4>극장 규모</h4>
                <div className="taste-options">
                  {meta.volumes.map((volume) => (
                    <button
                      key={volume}
                      type="button"
                      className={`taste-option ${
                        selectedVolume === volume ? 'selected' : ''
                      }`}
                      onClick={() =>
                        setSelectedVolume(selectedVolume === volume ? '' : volume)
                      }
                    >
                      {volume}
                    </button>
                  ))}
                </div>
              </div>

              <div className="taste-group">
                <h4>프로덕션</h4>
                <div className="taste-options">
                  {meta.productions.map((production) => (
                    <button
                      key={production}
                      type="button"
                      className={`taste-option ${
                        selectedProduction === production ? 'selected' : ''
                      }`}
                      onClick={() =>
                        setSelectedProduction(
                          selectedProduction === production ? '' : production
                        )
                      }
                    >
                      {production}
                    </button>
                  ))}
                </div>
              </div>

              <button
                className="taste-submit"
                onClick={handleProfileRecommend}
              >
                선택 완료
              </button>
            </>
          )}
        </section>

        {!showTasteSelection && (
          <aside className="random-section">
            <h3>이런 뮤지컬은 어떠세요?</h3>

            {randomMusical ? (
              <div className="random-card">
                <MusicalCard musical={randomMusical} />
              </div>
            ) : (
              <p>작품을 불러오는 중입니다...</p>
            )}
          </aside>
        )}
      </div>
    </div>
  );
}
