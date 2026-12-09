def test_scientific_dependencies():
    import astropy
    import astroquery
    import numpy
    import scipy

    assert all(module.__version__ for module in (astropy, astroquery, numpy, scipy))
