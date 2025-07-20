# docker/app/Dockerfile
FROM php:8.2-fpm

RUN apt-get update && apt-get install -y \
    git \
    unzip \
    libpq-dev \
    libzip-dev \
    libpng-dev \
    libxml2-dev \
    libjpeg-dev \
    zlib1g-dev \
    libonig-dev \
    && rm -rf /var/lib/apt/lists/*

# Installer les dépendances pour ajouter le dépôt Node.js
RUN apt-get update && apt-get install -y curl gnupg

# Ajouter le dépôt officiel Node.js 20.x (LTS)
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash -

# Installer Node.js (qui inclut npm)
RUN apt-get install -y nodejs

RUN docker-php-ext-install pdo_pgsql zip gd mbstring xml

COPY --from=composer:latest /usr/bin/composer /usr/bin/composer

WORKDIR /var/www/html

CMD ["php-fpm"]