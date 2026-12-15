"""Keep the build account out of source distributions."""

import tarfile

from setuptools import setup
from setuptools.command.sdist import sdist


def anonymous(member):
    member.uid = member.gid = 0
    member.uname = member.gname = ""
    return member


class PortableSource(sdist):
    def make_archive(self, base_name, format, **kwargs):
        if format != "gztar":
            return super().make_archive(base_name, format, **kwargs)
        filename = base_name + ".tar.gz"
        self.mkpath(self.dist_dir)
        if not self.dry_run:
            with tarfile.open(filename, "w:gz") as archive:
                archive.add(kwargs["base_dir"], filter=anonymous)
        return filename


setup(cmdclass={"sdist": PortableSource})
