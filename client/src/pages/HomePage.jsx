import { useState, useEffect, useLayoutEffect, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import MusicalCard from '../components/MusicalCard';
import './HomePage.css';

// 페이지 버튼 하나의 대략적인 너비 + 간격 (CSS와 맞춰서 조정)
const PAGE_BTN_WIDTH = 34; // 버튼 너비(약 28px) + gap(6px)
const ARROW_BTN_WIDTH = 34; // < > 버튼 너비 + gap

export default function HomePage() {
  const [musicalsData, setMusicalsData] = useState([]);
  const [searchTerm, setSearchTerm] = useState(
    () => sessionStorage.getItem('home-search-term') || ''
  );
  const [searchParams, setSearchParams] = useSearchParams();
  const currentPage = Number(searchParams.get('page')) || 1;
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [pagesPerBlock, setPagesPerBlock] = useState(5);
  const paginationRef = useRef(null);
  const itemsPerPage = 12;

  const setCurrentPage = (page) => {
    setSearchParams(page === 1 ? {} : { page }, { replace: false });
    window.scrollTo({
      top: 0,
      behavior: 'smooth'
    });
  };

  // FastAPI에서 공연 데이터 가져오기
  useEffect(() => {
    const fetchMusicals = async () => {
      try {
        const response = await fetch(`${import.meta.env.VITE_API_URL}/performances`);

        if (!response.ok) {
          throw new Error('공연 데이터를 불러오지 못했습니다.');
        }

        const data = await response.json();
        setMusicalsData(data);
      } catch (err) {
        console.error('공연 데이터 조회 실패:', err);
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchMusicals();
  }, []);

  // 페이지네이션 너비에 맞춰 한 번에 보여줄 페이지 수 계산
  useEffect(() => {
    const el = paginationRef.current;
    if (!el) return;

    const calculate = () => {
      const available = el.clientWidth - ARROW_BTN_WIDTH * 2;
      const count = Math.max(1, Math.floor(available / PAGE_BTN_WIDTH));
      setPagesPerBlock(count);
    };
    calculate();
    const observer = new ResizeObserver(calculate);
    observer.observe(el);
    return () => observer.disconnect();
  }, [loading, error]); // 로딩이 끝나 pagination이 렌더링된 뒤에 연결

  useLayoutEffect(() => {
    if (loading) return;

    const saved = sessionStorage.getItem('home-scroll-y');
    if (saved !== null) {
      window.scrollTo(0, Number(saved));
      sessionStorage.removeItem('home-scroll-y');
    }
  }, [loading]);

  // 검색 필터링
  const filteredMusicals = musicalsData.filter((m) => {
    const term = searchTerm.toLowerCase().trim();

    return (
      m.name?.toLowerCase().includes(term) ||
      m.genre?.some((g) => g.toLowerCase().includes(term)) ||
      m.volume?.toLowerCase().includes(term)
    );
  });

  // 페이지 계산
  const totalPages = Math.max(
    1,
    Math.ceil(filteredMusicals.length / itemsPerPage)
  );

  const startIndex = (currentPage - 1) * itemsPerPage;
  const currentMusicals = filteredMusicals.slice(
    startIndex,
    startIndex + itemsPerPage
  );

  // 블록 계산 (예: pagesPerBlock=5 → 1~5, 6~10, 11~15 ...)
  const currentBlock = Math.floor((currentPage - 1) / pagesPerBlock);
  const blockStart = currentBlock * pagesPerBlock + 1;
  const blockEnd = Math.min(blockStart + pagesPerBlock - 1, totalPages);
  const visiblePages = Array.from(
    { length: blockEnd - blockStart + 1 },
    (_, i) => blockStart + i
  );

  const hasPrevBlock = blockStart > 1;
  const hasNextBlock = blockEnd < totalPages;

  // 페이지 번호 버튼 클릭 전용 (스크롤 O)
  const goToPage = (page) => {
    setSearchParams(page === 1 ? {} : { page }, { replace: false });
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  // 검색 등으로 내부적으로 페이지만 리셋할 때 (스크롤 X)
  const resetPageSilently = (page) => {
    setSearchParams(page === 1 ? {} : { page }, { replace: false });
  };

  const handleSearchChange = (e) => {
    const value = e.target.value;
    setSearchTerm(value);
    sessionStorage.setItem('home-search-term', value);
    resetPageSilently(1);   // ← 스크롤 애니메이션 없이 조용히 1페이지로
  };

  if (loading) {
    return <div className="home-container">공연 데이터를 불러오는 중...</div>;
  }

  if (error) {
    return <div className="home-container">오류: {error}</div>;
  }

  return (
    <div className="home-container">
      <h2 className="page-title">뮤지컬 검색</h2>

      <div className="search-container">
        <input
          type="text"
          className="search-input"
          placeholder="제목, 장르, 극장 검색"
          value={searchTerm}
          onChange={handleSearchChange}
        />
      </div>

      {currentMusicals.length > 0 ? (
        <div className="musical-grid">
          {currentMusicals.map((m) => (
            <MusicalCard
              key={m.id}
              musical={m}
              onBeforeNavigate={() =>
                sessionStorage.setItem('home-scroll-y', String(window.scrollY))
              }
            />
          ))}
        </div>
      ) : (
        <div className="no-result">검색 결과가 없습니다.</div>
      )}

      <div className="pagination" ref={paginationRef}>
        <button
          disabled={!hasPrevBlock}
          onClick={() => goToPage(blockStart - pagesPerBlock)}
        >
          &lt;
        </button>

        {visiblePages.map((page) => (
          <button
            key={page}
            className={currentPage === page ? 'active' : ''}
            onClick={() => goToPage(page)}
          >
            {page}
          </button>
        ))}

        <button
          disabled={!hasNextBlock}
          onClick={() => goToPage(blockEnd + 1)}
        >
          &gt;
        </button>
      </div>
    </div>
  );
}