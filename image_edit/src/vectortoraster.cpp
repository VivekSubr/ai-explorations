#include "vectortoraster.h"

#include <QPainter>
#include <QSvgRenderer>

#include <cmath>

namespace {
constexpr int kMaximumDimension = 16384;
constexpr qint64 kMaximumPixels = 100'000'000;
}

QImage VectorToRaster::convert(
    const QByteArray &svg,
    const QSize &outputSize,
    QString *error)
{
    if (error) {
        error->clear();
    }

    QSvgRenderer renderer(svg);
    if (!renderer.isValid()) {
        if (error) {
            *error = QStringLiteral("The SVG data is invalid.");
        }
        return {};
    }

    QSize size = outputSize;
    if (!size.isValid()) {
        size = renderer.defaultSize();
        if (!size.isValid()) {
            const QSizeF viewBoxSize = renderer.viewBoxF().size();
            size = QSize(
                static_cast<int>(std::ceil(viewBoxSize.width())),
                static_cast<int>(std::ceil(viewBoxSize.height())));
        }
    }

    const qint64 pixelCount = static_cast<qint64>(size.width()) * size.height();
    if (!size.isValid() || size.width() > kMaximumDimension
        || size.height() > kMaximumDimension || pixelCount > kMaximumPixels) {
        if (error) {
            *error = QStringLiteral(
                "The requested raster size is invalid or exceeds the safety limit.");
        }
        return {};
    }

    QImage image(size, QImage::Format_ARGB32_Premultiplied);
    if (image.isNull()) {
        if (error) {
            *error = QStringLiteral("Could not allocate the raster image.");
        }
        return {};
    }

    image.fill(Qt::transparent);
    QPainter painter(&image);
    renderer.render(&painter, QRectF(QPointF(0, 0), QSizeF(size)));
    return image;
}
