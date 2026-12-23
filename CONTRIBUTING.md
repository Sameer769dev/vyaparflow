# Contributing to VyaparFlow

1. Fork the repository and create a feature branch (`git checkout -b feat/your-feature`).
2. Keep backend modules within the Python 3 standard library so local zero-dependency execution remains intact.
3. Sync any backend or frontend changes into `vercel/api/` and `vercel/public/` if you want the Vercel deployment folder updated.
4. Run the full test suite before opening a Pull Request:
   ```bash
   python3 -m unittest discover -s tests -v
   ```
5. Open a Pull Request describing your changes and test results.
