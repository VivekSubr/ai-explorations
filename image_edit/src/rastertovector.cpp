#include "rastertovector.h"

#include <QColor>
#include <QIODevice>
#include <QTextStream>

#include <map>
#include <tuple>
#include <utility>
#include <vector>

namespace {
struct VectorRectangle {
    int x;
    int y;
    int width;
    int height;
    QRgb color;
};

using RunKey = std::tuple<int, int, QRgb>;

QString opacityString(int alpha)
{
    QString opacity = QString::number(alpha / 255.0, 'f', 3);
    while (opacity.endsWith(QLatin1Char('0'))) {
        opacity.chop(1);
    }
    if (opacity.endsWith(QLatin1Char('.'))) {
        opacity.chop(1);
    }
    return opacity;
}
}

QByteArray RasterToVector::convert(const QImage &image, QString *error)
{
    if (error) {
        error->clear();
    }
    if (image.isNull() || image.width() <= 0 || image.height() <= 0) {
        if (error) {
            *error = QStringLiteral("The raster image is empty.");
        }
        return {};
    }

    const QImage source = image.convertToFormat(QImage::Format_ARGB32);
    std::vector<VectorRectangle> rectangles;
    std::map<RunKey, std::size_t> previousRowRuns;

    for (int y = 0; y < source.height(); ++y) {
        std::map<RunKey, std::size_t> currentRowRuns;
        int x = 0;

        while (x < source.width()) {
            const QRgb color = source.pixel(x, y);
            const int startX = x;
            while (x < source.width() && source.pixel(x, y) == color) {
                ++x;
            }

            if (qAlpha(color) == 0) {
                continue;
            }

            const RunKey key{startX, x - startX, color};
            const auto previous = previousRowRuns.find(key);
            if (previous != previousRowRuns.end()) {
                VectorRectangle &rectangle = rectangles.at(previous->second);
                ++rectangle.height;
                currentRowRuns.emplace(key, previous->second);
            } else {
                rectangles.push_back({startX, y, x - startX, 1, color});
                currentRowRuns.emplace(key, rectangles.size() - 1);
            }
        }

        previousRowRuns = std::move(currentRowRuns);
    }

    QByteArray svg;
    QTextStream stream(&svg, QIODevice::WriteOnly);
    stream << "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"" << source.width()
           << "\" height=\"" << source.height() << "\" viewBox=\"0 0 "
           << source.width() << ' ' << source.height()
           << "\" shape-rendering=\"crispEdges\">\n";

    for (const VectorRectangle &rectangle : rectangles) {
        const QColor color = QColor::fromRgba(rectangle.color);
        stream << "  <rect x=\"" << rectangle.x
               << "\" y=\"" << rectangle.y
               << "\" width=\"" << rectangle.width
               << "\" height=\"" << rectangle.height
               << "\" fill=\"" << color.name(QColor::HexRgb) << '"';
        if (color.alpha() < 255) {
            stream << " fill-opacity=\"" << opacityString(color.alpha()) << '"';
        }
        stream << "/>\n";
    }

    stream << "</svg>\n";
    stream.flush();
    return svg;
}
