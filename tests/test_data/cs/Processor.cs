using System;
using MyCompany.Models;

namespace MyCompany.Services
{
    public abstract class BaseProcessor {
        public abstract void Process();
    }

    // Partial osztály, ami örököl és implementál
    public partial class DataProcessor : BaseProcessor, IEntity {
        public int Id { get; set; } // Property -> attribute
        private Point _location;    // Field -> attribute

        public override void Process() {
            this.Process(1); // Belső hívás (calls) túlterhelt metódusra
            this.Id = 42;    // Property hivatkozás (references)
        }

        // Túlterhelt metódus (Overload)
        public void Process(int level) {
            _location.X = 10; // Mező hivatkozás (references)
        }
    }
}