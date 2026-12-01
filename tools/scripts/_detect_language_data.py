"""语言与框架检测静态配置。"""

from __future__ import annotations

# Framework detection patterns
FRAMEWORK_PATTERNS: dict[str, list[str]] = {
    "nextjs": ["next.config.js", "next.config.ts", "pages/", "app/"],
    "react": ["package.json", "react", "jsx", "tsx"],
    "vue": ["package.json", "vue", "vue.config.js"],
    "express": ["package.json", "express", "server.js"],
    "django": ["manage.py", "settings.py", "wsgi.py", "urls.py"],
    "fastapi": ["main.py", "fastapi", "uvicorn"],
    "flask": ["app.py", "flask"],
    "spring-boot": [
        "pom.xml",
        "build.gradle",
        "SpringApplication",
        "@SpringBootApplication",
    ],
    "rails": ["Gemfile", "rails", "config/application.rb"],
    "laravel": ["composer.json", "laravel", "artisan"],
    "dotnet": ["*.csproj", "*.sln", "Program.cs", "Startup.cs"],
    "go": ["go.mod", "go.sum", "main.go"],
    "rust": ["Cargo.toml", "Cargo.lock", "src/main.rs"],
}

# Config file to language/framework mapping
CONFIG_MARKERS: dict[str, str | list[str]] = {
    "tsconfig.json": "typescript",
    "pyproject.toml": "python",
    "requirements.txt": "python",
    "setup.py": "python",
    "Cargo.toml": "rust",
    "go.mod": "go",
    "pom.xml": ["java", "maven"],
    "build.gradle": ["java", "gradle"],
    "package.json": ["javascript", "typescript"],
    "composer.json": "php",
    "Gemfile": "ruby",
    "CMakeLists.txt": "cpp",
    "Makefile": ["c", "cpp"],
    "docker-compose.yml": "docker",
    "Dockerfile": "docker",
}
