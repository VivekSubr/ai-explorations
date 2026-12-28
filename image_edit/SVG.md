# Scalable Vector Graphics

An XML-based language for describing two-dimensional vector and mixed vector/raster graphics. Instead of storing pixels as PNG or JPEG do, it describes shapes, so an image stays sharp at any size.

Example - 

``
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
  <circle cx="50" cy="50" r="40" fill="steelblue"/>
  <text x="50" y="55" text-anchor="middle" fill="white">SVG</text>
</svg>
``