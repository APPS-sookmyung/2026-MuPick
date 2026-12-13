import './Footer.css';

export default function Footer() {
  return (
    <footer className="app-footer">
      <div className="footer-inner">
        <p className="footer-source">
          출처 : (재)예술경영지원센터 <a href="https://www.kopis.or.kr" target="_blank" rel="noopener noreferrer">공연예술통합전산망(KOPIS)</a>
        </p>
        <p className="footer-copy">© 2026 MuPick</p>
      </div>
    </footer>
  );
}