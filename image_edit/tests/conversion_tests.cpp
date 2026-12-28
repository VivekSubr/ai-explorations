#include "rastertovector.h"
#include "vectortoraster.h"

#include <gtest/gtest.h>

#include <QColor>
#include <QImage>
#include <QSize>
#include <QString>

TEST(RasterToVectorTest, RejectsEmptyImages)
{
    QString error;

    const QByteArray svg = RasterToVector::convert(QImage(), &error);

    EXPECT_TRUE(svg.isEmpty());
    EXPECT_FALSE(error.isEmpty());
}

TEST(RasterToVectorTest, MergesMatchingRunsAcrossRows)
{
    QImage image(3, 3, QImage::Format_ARGB32);
    image.fill(Qt::transparent);
    for (int y = 0; y < 2; ++y) {
        image.setPixelColor(0, y, QColor(QStringLiteral("#ff0000")));
        image.setPixelColor(1, y, QColor(QStringLiteral("#ff0000")));
        image.setPixelColor(2, y, QColor(QStringLiteral("#0000ff")));
    }

    QString error;
    const QByteArray svg = RasterToVector::convert(image, &error);

    EXPECT_TRUE(error.isEmpty());
    EXPECT_TRUE(svg.contains("width=\"3\" height=\"3\""));
    EXPECT_TRUE(svg.contains(
        "<rect x=\"0\" y=\"0\" width=\"2\" height=\"2\" fill=\"#ff0000\"/>"));
    EXPECT_TRUE(svg.contains(
        "<rect x=\"2\" y=\"0\" width=\"1\" height=\"2\" fill=\"#0000ff\"/>"));
    EXPECT_EQ(svg.count("<rect"), 2);
}

TEST(RasterToVectorTest, PreservesPartialOpacity)
{
    QImage image(1, 1, QImage::Format_ARGB32);
    image.setPixelColor(0, 0, QColor(12, 34, 56, 128));

    const QByteArray svg = RasterToVector::convert(image);

    EXPECT_TRUE(svg.contains("fill=\"#0c2238\""));
    EXPECT_TRUE(svg.contains("fill-opacity=\"0.502\""));
}

TEST(VectorToRasterTest, RejectsInvalidSvg)
{
    QString error;

    const QImage image = VectorToRaster::convert("not svg", {}, &error);

    EXPECT_TRUE(image.isNull());
    EXPECT_FALSE(error.isEmpty());
}

TEST(VectorToRasterTest, UsesIntrinsicDimensions)
{
    const QByteArray svg = R"SVG(
        <svg xmlns="http://www.w3.org/2000/svg" width="4" height="2">
          <rect width="4" height="2" fill="#ff0000"/>
        </svg>
    )SVG";

    QString error;
    const QImage image = VectorToRaster::convert(svg, {}, &error);

    EXPECT_TRUE(error.isEmpty());
    EXPECT_EQ(image.size(), QSize(4, 2));
    EXPECT_EQ(image.pixelColor(2, 1), QColor(QStringLiteral("#ff0000")));
}

TEST(VectorToRasterTest, ScalesToRequestedDimensions)
{
    const QByteArray svg = R"SVG(
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2 1">
          <rect width="2" height="1" fill="#00ff00"/>
        </svg>
    )SVG";

    const QImage image = VectorToRaster::convert(svg, QSize(8, 4));

    EXPECT_EQ(image.size(), QSize(8, 4));
    EXPECT_EQ(image.pixelColor(4, 2), QColor(QStringLiteral("#00ff00")));
}

TEST(ConversionTest, RoundTripRetainsSolidPixelColors)
{
    QImage source(2, 1, QImage::Format_ARGB32);
    source.setPixelColor(0, 0, QColor(QStringLiteral("#ff0000")));
    source.setPixelColor(1, 0, QColor(QStringLiteral("#0000ff")));

    const QByteArray svg = RasterToVector::convert(source);
    const QImage result = VectorToRaster::convert(svg);

    ASSERT_EQ(result.size(), source.size());
    EXPECT_EQ(result.pixelColor(0, 0), source.pixelColor(0, 0));
    EXPECT_EQ(result.pixelColor(1, 0), source.pixelColor(1, 0));
}
